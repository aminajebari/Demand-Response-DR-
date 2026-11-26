"""Data management, analytics, customers and segmentation endpoints."""
from __future__ import annotations

import io

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import customer_or_404, py, require_api_key, snapshot
from app.core.config import get_settings
from app.database.session import get_db
from app.models import DataQualityReport
from app.schemas import GenerateRequest, SegmentationRequest
from app.services import analytics
from app.services.datastore import Snapshot, generate_and_store, import_csv, store
from app.services.features import CLUSTERING_FEATURES, FEATURE_DESCRIPTIONS, detect_peak_window
from app.services.preprocessing import DataValidationError, time_series_integrity

router = APIRouter()
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


# ----------------------------------------------------------------- data -------
@router.post("/data/generate", tags=["data"], dependencies=[Depends(require_api_key)])
def generate(req: GenerateRequest, db: Session = Depends(get_db)):
    report = generate_and_store(db, req.n_customers, req.n_days, req.seed, req.start_date.isoformat())
    snap = store.get(db)
    run = analytics.run_segmentation(db, snap, None, 4, 8, req.seed)
    return {"status": "ok", "quality_report": report, "segmentation_run_id": run.id}


@router.post("/data/import", tags=["data"], dependencies=[Depends(require_api_key)])
async def import_readings(readings: UploadFile = File(...), customers: UploadFile | None = File(None),
                          db: Session = Depends(get_db)):
    """Import long-format CSV: customer_id,timestamp,energy_kwh[,category]."""
    async def _read(f: UploadFile) -> pd.DataFrame:
        raw = await f.read(MAX_UPLOAD_BYTES + 1)
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "File too large (max 20 MB)")
        try:
            return pd.read_csv(io.BytesIO(raw))
        except Exception as exc:  # noqa: BLE001 - report parse errors to the client
            raise HTTPException(422, f"Could not parse CSV: {exc}") from exc

    df = await _read(readings)
    cust = await _read(customers) if customers is not None else None
    if cust is not None and "id" not in cust.columns:
        raise HTTPException(422, "customers CSV must contain an 'id' column")
    try:
        report = import_csv(db, df, cust)
    except DataValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    snap = store.get(db)
    if snap.matrix.shape[1] >= 5 and len(snap.matrix) >= 48:
        analytics.run_segmentation(db, snap, None, 2, min(8, snap.matrix.shape[1] - 1), get_settings().random_seed)
    return {"status": "ok", "quality_report": report}


@router.get("/data/quality", tags=["data"])
def quality(db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    rep = db.scalars(select(DataQualityReport).order_by(DataQualityReport.id.desc()).limit(1)).first()
    return {"report": rep.report if rep else None, "source": rep.source if rep else None,
            "created_at": rep.created_at.isoformat() if rep else None,
            "integrity": time_series_integrity(snap.matrix)}


# ------------------------------------------------------------ analytics -------
@router.get("/analytics/overview", tags=["analytics"])
def overview(db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    return analytics.overview(snap, analytics.latest_run(db))


@router.get("/analytics/system-load", tags=["analytics"])
def system_load(granularity: str = Query("hourly", pattern="^(hourly|daily|weekly_profile|average_day)$"),
                snap: Snapshot = Depends(snapshot)):
    return analytics.system_load(snap, granularity)


@router.get("/analytics/heatmap", tags=["analytics"])
def heatmap(customer_id: str | None = None, snap: Snapshot = Depends(snapshot)):
    if customer_id:
        customer_or_404(snap, customer_id)
    return analytics.heatmap(snap, customer_id)


@router.get("/analytics/peaks", tags=["analytics"])
def peaks(width: int = Query(4, ge=1, le=8), snap: Snapshot = Depends(snapshot)):
    return detect_peak_window(snap.matrix, width)


# ------------------------------------------------------------ customers -------
@router.get("/customers", tags=["customers"])
def list_customers(category: str | None = Query(None, pattern="^(residential|commercial|industrial)$"),
                   segment: str | None = None, search: str | None = Query(None, max_length=16),
                   sort: str = Query("daily_kwh", pattern="^(id|daily_kwh|max_kw|flex_kw|peak_kwh_share)$"),
                   order: str = Query("desc", pattern="^(asc|desc)$"),
                   limit: int = Query(200, ge=1, le=1000), offset: int = Query(0, ge=0),
                   db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    segs = analytics.segment_map(analytics.latest_run(db))
    cust = snap.customers.set_index("id")
    f = snap.features
    rows = []
    for cid in f.index:
        c = cust.loc[cid]
        if category and c["category"] != category:
            continue
        if segment and segs.get(cid) != segment:
            continue
        if search and search.lower() not in cid.lower():
            continue
        r = f.loc[cid]
        rows.append({"id": cid, "category": c["category"], "segment": segs.get(cid),
                     "daily_kwh": round(float(r.daily_kwh), 2), "avg_kw": round(float(r.avg_kw), 3),
                     "max_kw": round(float(r.max_kw), 2), "peak_kwh_share": round(float(r.peak_kwh_share), 4),
                     "flex_kw": round(float(r.flex_kw), 3), "flex_share": round(float(r.flex_share), 4),
                     "consent_dr_programs": bool(c["consent_dr_programs"])})
    rows.sort(key=lambda x: x[sort], reverse=(order == "desc"))
    return {"total": len(rows), "items": rows[offset: offset + limit]}


@router.get("/customers/{customer_id}", tags=["customers"])
def get_customer(customer_id: str, db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    cust = customer_or_404(snap, customer_id)
    run = analytics.latest_run(db)
    a = next((a for a in run.assignments if a.customer_id == customer_id), None) if run else None
    return {"customer": cust, "features": analytics.features_payload(snap, customer_id),
            "segment": {"label": a.segment_label, "cluster_id": a.cluster_id,
                        "distance_to_centroid": a.distance_to_centroid} if a else None}


@router.get("/customers/{customer_id}/consumption", tags=["customers"])
def customer_consumption(customer_id: str,
                         granularity: str = Query("hourly", pattern="^(hourly|daily|average_day)$"),
                         start: str | None = None, end: str | None = None,
                         db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    customer_or_404(snap, customer_id)
    segs = analytics.segment_map(analytics.latest_run(db))
    members = [c for c, s in segs.items() if s == segs.get(customer_id)] if customer_id in segs else None
    try:
        return analytics.customer_consumption(snap, customer_id, granularity, start, end, members)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


# --------------------------------------------------------- segmentation -------
@router.post("/segmentation/run", tags=["segmentation"], dependencies=[Depends(require_api_key)])
def run_segmentation(req: SegmentationRequest, db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    try:
        run = analytics.run_segmentation(db, snap, req.k, req.k_min, req.k_max, get_settings().random_seed)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _run_payload(run, snap)


@router.get("/segmentation/latest", tags=["segmentation"])
def latest_segmentation(db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    run = analytics.latest_run(db)
    if run is None:
        raise HTTPException(404, "No segmentation run yet")
    return _run_payload(run, snap)


def _run_payload(run, snap: Snapshot) -> dict:
    f = snap.features
    cust = snap.customers.set_index("id")
    return {
        "run_id": run.id, "created_at": run.created_at.isoformat(), "k": run.k, "k_selection": run.k_selection,
        "silhouette": run.silhouette, "evaluation": run.evaluation, "profiles": run.profiles,
        "features_used": CLUSTERING_FEATURES,
        "feature_descriptions": {k: FEATURE_DESCRIPTIONS[k] for k in CLUSTERING_FEATURES},
        "validation": run.validation,
        "assignments": [
            {"customer_id": a.customer_id, "cluster_id": a.cluster_id, "segment": a.segment_label,
             "category": py(cust.loc[a.customer_id, "category"]),
             "distance": a.distance_to_centroid,
             "avg_kw": round(float(f.loc[a.customer_id, "avg_kw"]), 3),
             "daily_kwh": round(float(f.loc[a.customer_id, "daily_kwh"]), 2),
             "max_kw": round(float(f.loc[a.customer_id, "max_kw"]), 2),
             "peak_kwh_share": round(float(f.loc[a.customer_id, "peak_kwh_share"]), 4),
             "evening_share": round(float(f.loc[a.customer_id, "evening_share"]), 4),
             "flex_kw": round(float(f.loc[a.customer_id, "flex_kw"]), 3),
             "flex_share": round(float(f.loc[a.customer_id, "flex_share"]), 4)}
            for a in sorted(run.assignments, key=lambda x: x.customer_id) if a.customer_id in f.index
        ],
    }
