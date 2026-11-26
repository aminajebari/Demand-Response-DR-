"""Consumption analytics and segmentation persistence."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import SegmentAssignment, SegmentationRun
from app.services.clustering import run_clustering, validation_against_ground_truth
from app.services.datastore import Snapshot
from app.services.features import FEATURE_DESCRIPTIONS, detect_peak_window

DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _r(x, n=2):
    return round(float(x), n)


def latest_run(db: Session) -> SegmentationRun | None:
    return db.scalars(
        select(SegmentationRun).options(selectinload(SegmentationRun.assignments))
        .order_by(SegmentationRun.id.desc()).limit(1)
    ).first()


def segment_map(run: SegmentationRun | None) -> dict[str, str]:
    return {a.customer_id: a.segment_label for a in run.assignments} if run else {}


def run_segmentation(db: Session, snap: Snapshot, k: int | None, k_min: int, k_max: int, seed: int) -> SegmentationRun:
    feats = snap.features
    res = run_clustering(feats, snap.customers, k=k, k_min=k_min, k_max=k_max, seed=seed)
    ids = list(feats.index)
    run = SegmentationRun(
        k=res.k, silhouette=round(res.silhouette, 4), k_selection=res.k_selection, evaluation=res.evaluation,
        profiles=res.profiles, feature_names=list(feats.columns),
        validation=validation_against_ground_truth(res.labels, snap.customers, ids),
    )
    db.add(run)
    db.flush()
    for cid, lab, dist in zip(ids, res.labels, res.distances):
        db.add(SegmentAssignment(run_id=run.id, customer_id=cid, cluster_id=int(lab),
                                 segment_label=res.segment_labels[int(lab)], distance_to_centroid=_r(dist, 4)))
    db.commit()
    return latest_run(db)


def overview(snap: Snapshot, run: SegmentationRun | None) -> dict:
    m, f, cust = snap.matrix, snap.features, snap.customers
    load = m.sum(axis=1)
    cat = cust.set_index("id")["category"]
    by_cat = {c: _r(m[cat[cat == c].index].to_numpy().sum() / 1000, 3) for c in sorted(cat.unique())}
    peak = detect_peak_window(m)
    top = f.sort_values("daily_kwh", ascending=False).head(10)
    segs = segment_map(run)
    n_days = len(m) / 24
    return {
        "synthetic_data": bool(cust["generator_profile"].notna().all()) if "generator_profile" in cust else False,
        "period_start": m.index.min().isoformat(),
        "period_end": m.index.max().isoformat(),
        "n_days": int(n_days),
        "n_customers": int(m.shape[1]),
        "customers_by_category": cat.value_counts().to_dict(),
        "total_energy_mwh": _r(m.to_numpy().sum() / 1000, 3),
        "energy_by_category_mwh": by_cat,
        "avg_daily_energy_mwh": _r(m.to_numpy().sum() / 1000 / n_days, 3),
        "system_peak_kw": peak["system_peak_kw"],
        "system_peak_timestamp": peak["system_peak_timestamp"],
        "average_load_kw": _r(load.mean()),
        "load_factor": _r(load.mean() / load.max(), 4),
        "peak_window": peak,
        "portfolio_flex_kw": _r(f["flex_kw"].sum()),
        "portfolio_flex_pct_of_peak": _r(100 * f["flex_kw"].sum() / load.max(), 2),
        "segmentation": {"k": run.k, "silhouette": run.silhouette, "run_id": run.id,
                         "created_at": run.created_at.isoformat()} if run else None,
        "top_consumers": [
            {"customer_id": cid, "category": cat[cid], "segment": segs.get(cid),
             "daily_kwh": _r(r.daily_kwh), "max_kw": _r(r.max_kw), "peak_kwh_share": _r(r.peak_kwh_share, 4),
             "flex_kw": _r(r.flex_kw, 3)}
            for cid, r in top.iterrows()
        ],
    }


def system_load(snap: Snapshot, granularity: str = "hourly", by_category: bool = True) -> dict:
    m = snap.matrix
    cat = snap.customers.set_index("id")["category"]
    groups = {c: m[cat[cat == c].index].sum(axis=1) for c in sorted(cat.unique())} if by_category else {}
    total = m.sum(axis=1)
    if granularity == "hourly":
        frame = pd.DataFrame({"total": total, **groups})
        if snap.temperature is not None:
            frame["temperature_c"] = snap.temperature.reindex(frame.index)
        points = [{"timestamp": ts.isoformat(), **{k: _r(v) for k, v in row.items() if pd.notna(v)}}
                  for ts, row in frame.iterrows()]
        return {"granularity": "hourly", "unit": "kW", "points": points}
    if granularity == "daily":
        frame = pd.DataFrame({"total": total, **groups}).resample("D").sum()
        peak = total.resample("D").max()
        return {"granularity": "daily", "unit": "kWh/day", "points": [
            {"date": d.date().isoformat(), "weekday": DOW[d.dayofweek], "peak_kw": _r(peak[d]),
             **{k: _r(v) for k, v in row.items()}} for d, row in frame.iterrows()]}
    if granularity == "weekly_profile":
        frame = pd.DataFrame({"total": total, **groups})
        g = frame.groupby([frame.index.dayofweek, frame.index.hour]).mean()
        return {"granularity": "weekly_profile", "unit": "kW", "points": [
            {"dow": DOW[d], "hour": int(h), "label": f"{DOW[d]} {h:02d}h", **{k: _r(v) for k, v in row.items()}}
            for (d, h), row in g.iterrows()]}
    if granularity == "average_day":
        frame = pd.DataFrame({"total": total, **groups})
        we = frame.index.dayofweek >= 5
        wd_prof = frame[~we].groupby(frame[~we].index.hour).mean()
        we_prof = frame[we].groupby(frame[we].index.hour).mean() if we.any() else wd_prof * np.nan
        return {"granularity": "average_day", "unit": "kW", "points": [
            {"hour": int(h), "weekday_total": _r(wd_prof.loc[h, "total"]),
             "weekend_total": _r(we_prof.loc[h, "total"]) if pd.notna(we_prof.loc[h, "total"]) else None,
             **{f"weekday_{k}": _r(v) for k, v in wd_prof.loc[h].items() if k != "total"}}
            for h in range(24)]}
    raise ValueError("granularity must be hourly, daily, weekly_profile or average_day")


def heatmap(snap: Snapshot, customer_id: str | None = None) -> dict:
    s = snap.matrix[customer_id] if customer_id else snap.matrix.sum(axis=1)
    df = s.to_frame("v")
    df["date"], df["hour"] = df.index.date, df.index.hour
    piv = df.pivot(index="date", columns="hour", values="v")
    return {"unit": "kW", "dates": [d.isoformat() for d in piv.index], "hours": list(range(24)),
            "values": [[_r(v) for v in row] for row in piv.to_numpy()],
            "max": _r(piv.to_numpy().max()), "min": _r(piv.to_numpy().min())}


def customer_consumption(snap: Snapshot, customer_id: str, granularity: str = "hourly",
                         start: str | None = None, end: str | None = None,
                         segment_members: list[str] | None = None) -> dict:
    s = snap.matrix[customer_id]
    if start:
        s = s[s.index >= pd.Timestamp(start)]
    if end:
        s = s[s.index < pd.Timestamp(end) + pd.Timedelta(days=1)]
    if s.empty:
        raise ValueError("No data in the requested period")
    if granularity == "hourly":
        temp = snap.temperature.reindex(s.index) if snap.temperature is not None else None
        pts = [{"timestamp": ts.isoformat(), "kw": _r(v, 3),
                **({"temperature_c": _r(temp[ts], 1)} if temp is not None else {})} for ts, v in s.items()]
    elif granularity == "daily":
        d = s.resample("D")
        pts = [{"date": ts.date().isoformat(), "weekday": DOW[ts.dayofweek], "kwh": _r(v, 3), "peak_kw": _r(p, 3)}
               for (ts, v), p in zip(d.sum().items(), d.max().to_numpy())]
    elif granularity == "average_day":
        we = s.index.dayofweek >= 5
        wd = s[~we].groupby(s[~we].index.hour).mean()
        wk = s[we].groupby(s[we].index.hour).mean() if we.any() else None
        seg = None
        if segment_members:
            sm = snap.matrix[segment_members].mean(axis=1)
            seg = sm.groupby(sm.index.hour).mean()
        pts = [{"hour": h, "weekday_kw": _r(wd.get(h, np.nan), 3),
                "weekend_kw": _r(wk.get(h, np.nan), 3) if wk is not None else None,
                "segment_avg_kw": _r(seg[h], 3) if seg is not None else None} for h in range(24)]
    else:
        raise ValueError("granularity must be hourly, daily or average_day")
    return {"customer_id": customer_id, "granularity": granularity, "unit": "kW (hourly) / kWh (daily)",
            "points": pts}


def features_payload(snap: Snapshot, customer_id: str) -> dict:
    row = snap.features.loc[customer_id]
    return {k: (_r(v, 4) if isinstance(v, (float, np.floating)) else v) for k, v in row.items()}


FEATURE_DOCS = FEATURE_DESCRIPTIONS
