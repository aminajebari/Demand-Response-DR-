"""Demand-Response endpoints: recommendations, baselines, campaigns, tariffs,
impact evaluation, customer portal (digital channels) and system info."""
from __future__ import annotations

import platform
from datetime import date

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import customer_or_404, require_api_key, snapshot
from app.core.config import get_settings
from app.core.domain import (
    CAMPAIGN_OBJECTIVES,
    DEFAULT_TARIFF_PARAMS,
    FLEX_APPLIANCE_BONUS,
    FLEX_BASE_FRACTION,
    MECHANISMS,
    PARTICIPATION_PROBABILITY,
    PEAK_HOURS,
    RECO_ASSUMPTIONS,
    UNITS,
)
from app.database.session import get_db
from app.models import Campaign, Notification
from app.schemas import CampaignCreate, ChatRequest, TariffSimulationRequest
from app.services import analytics, campaigns as camp_svc
from app.services.baseline import baseline_accuracy, comparable_days_baseline
from app.services.chat_assistant import answer as chat_answer
from app.services.datastore import Snapshot
from app.services.features import detect_peak_window, flexible_fraction
from app.services.recommendations import generate_recommendations
from app.services.tariffs import TARIFF_INFO, compare_tariffs, merge_params

router = APIRouter()


def _recs(snap: Snapshot, customer: dict, window=None, tariff="tou") -> dict:
    return generate_recommendations(customer, snap.matrix[customer["id"]], snap.temperature, window=window,
                                    tariff=tariff, emission_factor=get_settings().emission_factor_kg_per_kwh)


def _default_events(snap: Snapshot, n: int = 3) -> list[str]:
    return camp_svc.suggest_event_days(snap.matrix, n)


# ------------------------------------------------------- recommendations -------
@router.get("/recommendations", tags=["recommendations"])
def portfolio_recommendations(segment: str | None = None, limit: int = Query(25, ge=1, le=1000),
                              db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    """Rank customers by recommended peak reduction (portfolio view)."""
    segs = analytics.segment_map(analytics.latest_run(db))
    out, by_rule = [], {}
    for cid in snap.matrix.columns:
        if segment and segs.get(cid) != segment:
            continue
        r = _recs(snap, customer_or_404(snap, cid))
        s = r["summary"]
        for rec in r["recommendations"]:
            by_rule[rec["rule"]] = by_rule.get(rec["rule"], 0) + 1
        out.append({"customer_id": cid, "segment": segs.get(cid),
                    "category": snap.customers.set_index("id").loc[cid, "category"],
                    "n_recommendations": s["count"], "peak_reduction_kw": s["peak_reduction_kw"],
                    "energy_shifted_kwh_month": s["energy_shifted_kwh_month"],
                    "energy_avoided_kwh_month": s["energy_avoided_kwh_month"], "savings_month": s["savings_month"],
                    "top_action": r["recommendations"][0]["title"] if r["recommendations"] else None})
    out.sort(key=lambda x: x["peak_reduction_kw"], reverse=True)
    totals = {k: round(sum(o[k] for o in out), 2) for k in
              ["peak_reduction_kw", "energy_shifted_kwh_month", "energy_avoided_kwh_month", "savings_month"]}
    return {"total_customers": len(out), "totals": totals, "items": out[:limit], "by_rule": by_rule}


@router.get("/recommendations/{customer_id}", tags=["recommendations"])
def customer_recommendations(customer_id: str, tariff: str = Query("tou", pattern="^(flat|tou)$"),
                             window_start_hour: int = Query(PEAK_HOURS[0], ge=0, le=23),
                             window_end_hour: int = Query(PEAK_HOURS[-1] + 1, ge=1, le=24),
                             snap: Snapshot = Depends(snapshot)):
    if window_end_hour <= window_start_hour:
        raise HTTPException(422, "window_end_hour must be greater than window_start_hour")
    cust = customer_or_404(snap, customer_id)
    return _recs(snap, cust, list(range(window_start_hour, window_end_hour)), tariff)


# --------------------------------------------------------------- baseline -------
@router.get("/baseline/{customer_id}", tags=["baseline"])
def baseline(customer_id: str, day: date, method: str = Query("average", pattern="^(average|high_x_of_y)$"),
             n_days: int = Query(10, ge=2, le=20), adjust: bool = False,
             snap: Snapshot = Depends(snapshot)):
    customer_or_404(snap, customer_id)
    s = snap.matrix[customer_id]
    try:
        b = comparable_days_baseline(s, day, n_days=n_days, method=method,
                                     adjustment_hours=[13, 14, 15] if adjust else None)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    actual = s[s.index.normalize() == pd.Timestamp(day)].to_numpy()
    return {"customer_id": customer_id, "date": day.isoformat(), "method": method, "days_used": b["days_used"],
            "adjustment_factor": b["adjustment_factor"],
            "hours": list(range(24)), "baseline": [round(float(v), 3) for v in b["baseline"]],
            "actual": [round(float(v), 3) for v in actual],
            "accuracy_in_peak_window": baseline_accuracy(b["baseline"], actual, PEAK_HOURS),
            "note": "No DR event happened in the synthetic data, so 'actual' is the true counterfactual: the "
                    "difference measures the baseline method's error."}


# -------------------------------------------------------------- campaigns -------
def _campaign_or_404(db: Session, campaign_id: int) -> Campaign:
    c = db.scalars(select(Campaign).options(selectinload(Campaign.targets))
                   .where(Campaign.id == campaign_id)).first()
    if c is None:
        raise HTTPException(404, f"Campaign {campaign_id} not found")
    return c


def _campaign_payload(c: Campaign, detail: bool = False) -> dict:
    out = {"id": c.id, "name": c.name, "objective": c.objective, "mechanism": c.mechanism,
           "incentive_value": c.incentive_value, "target_segments": c.target_segments,
           "window": f"{c.window_start_hour:02d}:00-{c.window_end_hour:02d}:00",
           "window_start_hour": c.window_start_hour, "window_end_hour": c.window_end_hour,
           "event_dates": c.event_dates, "max_customers": c.max_customers, "status": c.status,
           "created_at": c.created_at.isoformat(), "n_targets": len(c.targets),
           "expected_reduction_kw": round(sum(t.expected_reduction_kw * t.participation_probability
                                              for t in c.targets), 2),
           "headline": {k: c.results[k] for k in ("participation_rate", "peak_reduction_pct", "energy_shifted_kwh",
                                                  "energy_avoided_kwh", "customer_savings_total")}
           if c.results else None}
    if detail:
        out["targets"] = [{"customer_id": t.customer_id, "segment": t.segment_label,
                           "priority_score": t.priority_score, "expected_reduction_kw": t.expected_reduction_kw,
                           "participation_probability": t.participation_probability, "channel": t.channel,
                           "top_recommendation": t.recommendations[0]["title"] if t.recommendations else None,
                           "participated": t.participated, "response_intensity": t.response_intensity,
                           "result": t.result} for t in sorted(c.targets, key=lambda t: -t.priority_score)]
        out["results"] = c.results
    return out


@router.get("/campaigns/options", tags=["campaigns"])
def campaign_options(db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    run = analytics.latest_run(db)
    dates = sorted({d.date().isoformat() for d in snap.matrix.index.normalize()})
    return {"objectives": CAMPAIGN_OBJECTIVES, "mechanisms": MECHANISMS,
            "segments": sorted({a.segment_label for a in run.assignments}) if run else [],
            "available_dates": dates[1:], "suggested_event_dates": _default_events(snap),
            "suggested_window": detect_peak_window(snap.matrix, 4),
            "default_incentives": {"ptr": DEFAULT_TARIFF_PARAMS["ptr"]["rebate"],
                                   "cpp": DEFAULT_TARIFF_PARAMS["cpp"]["critical"]}}


@router.get("/campaigns", tags=["campaigns"])
def list_campaigns(db: Session = Depends(get_db)):
    cs = db.scalars(select(Campaign).options(selectinload(Campaign.targets)).order_by(Campaign.id.desc())).all()
    return [_campaign_payload(c) for c in cs]


@router.post("/campaigns", status_code=201, tags=["campaigns"], dependencies=[Depends(require_api_key)])
def create_campaign(req: CampaignCreate, db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    try:
        c = camp_svc.create_campaign(db, snap, analytics.latest_run(db), req.model_dump(mode="json"),
                                     get_settings().random_seed)
    except camp_svc.CampaignError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    return _campaign_payload(_campaign_or_404(db, c.id), detail=True)


@router.get("/campaigns/{campaign_id}", tags=["campaigns"])
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    return _campaign_payload(_campaign_or_404(db, campaign_id), detail=True)


@router.post("/campaigns/{campaign_id}/simulate", tags=["campaigns"], dependencies=[Depends(require_api_key)])
def simulate(campaign_id: int, db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    c = _campaign_or_404(db, campaign_id)
    try:
        camp_svc.simulate_campaign(db, snap, c, analytics.latest_run(db))
    except camp_svc.CampaignError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _campaign_payload(_campaign_or_404(db, campaign_id), detail=True)


@router.delete("/campaigns/{campaign_id}", status_code=204, tags=["campaigns"],
               dependencies=[Depends(require_api_key)])
def delete_campaign(campaign_id: int, db: Session = Depends(get_db)):
    c = _campaign_or_404(db, campaign_id)
    for n in db.scalars(select(Notification).where(Notification.campaign_id == campaign_id)).all():
        db.delete(n)
    db.delete(c)
    db.commit()


@router.get("/campaigns/{campaign_id}/notifications", tags=["campaigns"])
def campaign_notifications(campaign_id: int, db: Session = Depends(get_db)):
    _campaign_or_404(db, campaign_id)
    ns = db.scalars(select(Notification).where(Notification.campaign_id == campaign_id)).all()
    return [_notif(n) for n in ns]


def _notif(n: Notification) -> dict:
    return {"id": n.id, "campaign_id": n.campaign_id, "customer_id": n.customer_id, "channel": n.channel,
            "title": n.title, "message": n.message, "created_at": n.created_at.isoformat(), "is_read": n.is_read}


# ---------------------------------------------------------------- tariffs -------
@router.get("/tariffs", tags=["tariffs"])
def tariffs():
    return {"defaults": DEFAULT_TARIFF_PARAMS, "info": TARIFF_INFO, "currency": "EUR (illustrative)",
            "disclaimer": "Illustrative prices only — not official tariffs of any country or utility."}


@router.post("/tariffs/simulate", tags=["tariffs"])
def simulate_tariffs(req: TariffSimulationRequest, db: Session = Depends(get_db),
                     snap: Snapshot = Depends(snapshot)):
    if req.window_end_hour <= req.window_start_hour:
        raise HTTPException(422, "window_end_hour must be greater than window_start_hour")
    segs = analytics.segment_map(analytics.latest_run(db))
    if req.scope == "customer":
        if not req.customer_id:
            raise HTTPException(422, "customer_id is required for scope=customer")
        customer_or_404(snap, req.customer_id)
        ids = [req.customer_id]
    elif req.scope == "segment":
        ids = [c for c, s in segs.items() if s == req.segment]
        if not ids:
            raise HTTPException(404, f"Segment '{req.segment}' not found")
    else:
        ids = list(snap.matrix.columns)
    events = [d.isoformat() for d in req.event_dates] if req.event_dates else _default_events(snap)
    available = {d.date().isoformat() for d in snap.matrix.index.normalize()}
    if any(e not in available for e in events):
        raise HTTPException(422, "Event dates must be inside the dataset period")
    cust = snap.customers.set_index("id")
    flex = {c: flexible_fraction(cust.loc[c].to_dict()) for c in ids}
    params = merge_params(req.params.model_dump(exclude_none=True) if req.params else None)
    res = compare_tariffs(snap.matrix, ids, flex, params, [pd.Timestamp(e).date() for e in events],
                          list(range(req.window_start_hour, req.window_end_hour)), req.responsiveness,
                          req.reduction_share, snap.matrix.sum(axis=1))
    return {"scope": req.scope, "n_customers": len(ids), "event_dates": events, "params": params,
            "responsiveness": req.responsiveness, "reduction_share": req.reduction_share, **res,
            "benefit_views": {
                "consumer": "Change in the customer's bill (EUR).",
                "utility": "Change in the supplier's wholesale procurement cost for these customers, priced with "
                           "the synthetic wholesale curve (EUR).",
                "system": "Change in the portfolio's coincident peak (kW) and load factor.",
            }}


# ----------------------------------------------------------------- impact -------
@router.get("/impact", tags=["impact"])
def impact(campaign_id: int | None = None, db: Session = Depends(get_db)):
    q = select(Campaign).options(selectinload(Campaign.targets)).where(Campaign.status == "simulated")
    simulated = db.scalars(q.order_by(Campaign.id.desc())).all()
    if not simulated:
        return {"available": False, "message": "No simulated campaign yet. Create and simulate a campaign first.",
                "campaigns": []}
    selected = next((c for c in simulated if c.id == campaign_id), None) if campaign_id else simulated[0]
    if selected is None:
        raise HTTPException(404, f"Simulated campaign {campaign_id} not found")
    return {"available": True, "campaign": _campaign_payload(selected), "results": selected.results,
            "campaigns": [_campaign_payload(c) for c in simulated]}


# ----------------------------------------------------------------- portal -------
def _portal_context(db: Session, snap: Snapshot, customer_id: str, with_tariffs: bool = False) -> dict:
    cust = customer_or_404(snap, customer_id)
    segs = analytics.segment_map(analytics.latest_run(db))
    ctx = {"customer": cust, "features": analytics.features_payload(snap, customer_id),
           "segment": segs.get(customer_id), "recommendations": _recs(snap, cust)}
    if with_tariffs:
        flex = {customer_id: flexible_fraction(cust)}
        res = compare_tariffs(snap.matrix, [customer_id], flex, merge_params(None),
                              [pd.Timestamp(e).date() for e in _default_events(snap)], PEAK_HOURS, 0.5, 0.2,
                              snap.matrix.sum(axis=1))
        ctx["tariffs"] = res["results"]
    return ctx


@router.get("/portal/{customer_id}/display", tags=["portal"])
def in_home_display(customer_id: str, hour: int = Query(19, ge=0, le=23), db: Session = Depends(get_db),
                    snap: Snapshot = Depends(snapshot)):
    """Simulated in-home display. The 'current' time is a simulation clock on the
    last day of the dataset (selectable hour), not the real time."""
    ctx = _portal_context(db, snap, customer_id)
    s = snap.matrix[customer_id]
    last_day = s.index.normalize().max()
    now = last_day + pd.Timedelta(hours=hour)
    last24 = s[(s.index > now - pd.Timedelta(hours=24)) & (s.index <= now)]
    typical = s[s.index.hour == hour].mean()
    in_peak = hour in PEAK_HOURS
    upcoming = (PEAK_HOURS[0] - hour) if hour < PEAK_HOURS[0] else None
    notes = db.scalars(select(Notification).where(Notification.customer_id == customer_id)
                       .order_by(Notification.id.desc()).limit(1)).all()
    top = ctx["recommendations"]["recommendations"][:1]
    return {"customer_id": customer_id, "simulated_time": now.isoformat(),
            "current_kw": round(float(s.get(now, np.nan)), 3), "typical_kw_this_hour": round(float(typical), 3),
            "today_kwh_so_far": round(float(s[(s.index >= last_day) & (s.index <= now)].sum()), 2),
            "last_24h": [{"timestamp": ts.isoformat(), "kw": round(float(v), 3)} for ts, v in last24.items()],
            "peak_warning": {"active": in_peak, "starts_in_hours": upcoming,
                             "window": f"{PEAK_HOURS[0]:02d}:00-{PEAK_HOURS[-1] + 1:02d}:00"},
            "recommendation": top[0] if top else None,
            "potential_savings_month": ctx["recommendations"]["summary"]["savings_month"],
            "latest_campaign_message": _notif(notes[0]) if notes else None,
            "segment": ctx["segment"]}


@router.get("/portal/{customer_id}/summary", tags=["portal"])
def portal_summary(customer_id: str, db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    ctx = _portal_context(db, snap, customer_id, with_tariffs=True)
    from app.models import CampaignTarget  # local import to keep the module header light
    parts = db.scalars(select(CampaignTarget).where(CampaignTarget.customer_id == customer_id)).all()
    savings = [{"campaign_id": t.campaign_id, "participated": t.participated,
                "savings": (t.result or {}).get("savings"),
                "window_reduction_kwh": (t.result or {}).get("window_reduction_true_kwh")} for t in parts]
    return {"customer": ctx["customer"], "features": ctx["features"], "segment": ctx["segment"],
            "recommendations": ctx["recommendations"],
            "tariffs": [{k: t[k] for k in ("tariff", "name", "bill_before", "bill_after", "consumer_savings",
                                           "avg_price", "price_curve_avg_day", "advantages", "disadvantages")}
                        for t in ctx["tariffs"]],
            "campaign_history": savings}


@router.get("/portal/{customer_id}/notifications", tags=["portal"])
def portal_notifications(customer_id: str, db: Session = Depends(get_db), snap: Snapshot = Depends(snapshot)):
    customer_or_404(snap, customer_id)
    ns = db.scalars(select(Notification).where(Notification.customer_id == customer_id)
                    .order_by(Notification.id.desc())).all()
    return [_notif(n) for n in ns]


@router.post("/portal/{customer_id}/chat", tags=["portal"])
def portal_chat(customer_id: str, req: ChatRequest, db: Session = Depends(get_db),
                snap: Snapshot = Depends(snapshot)):
    ctx = _portal_context(db, snap, customer_id, with_tariffs=True)
    try:
        return chat_answer(req.question, ctx)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


# ----------------------------------------------------------------- system -------
@router.get("/system/info", tags=["system"])
def system_info(db: Session = Depends(get_db)):
    import fastapi
    import sklearn
    import sqlalchemy

    s = get_settings()
    run = analytics.latest_run(db)
    return {
        "app": s.app_name, "version": s.version,
        "versions": {"python": platform.python_version(), "fastapi": fastapi.__version__,
                     "pandas": pd.__version__, "numpy": np.__version__, "scikit-learn": sklearn.__version__,
                     "sqlalchemy": sqlalchemy.__version__},
        "database": s.database_url.split("://")[0],
        "auth_mode": "api_key" if s.api_key else "open demo mode (set DR_API_KEY to protect write endpoints)",
        "units": UNITS,
        "random_seed": s.random_seed,
        "emission_factor_kg_per_kwh": s.emission_factor_kg_per_kwh,
        "assumptions": {"flex_base_fraction": FLEX_BASE_FRACTION, "flex_appliance_bonus": FLEX_APPLIANCE_BONUS,
                        "recommendation": RECO_ASSUMPTIONS, "participation_probability": PARTICIPATION_PROBABILITY,
                        "tariffs": DEFAULT_TARIFF_PARAMS},
        "segmentation_validation": run.validation if run else None,
    }
