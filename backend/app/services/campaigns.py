"""DR campaign management: targeting, personalised messaging, simulation and
impact measurement.

Simulation honesty
------------------
The meter data is synthetic and contains no real DR response. A campaign is
therefore *simulated*: participating customers' event-day load is modified
according to their personalised recommendations. Because the unmodified
series is known, the simulator has an exact counterfactual ("true baseline").
The impact report shows BOTH:
* simulated outcomes against the true counterfactual (what really changed in
  the simulation), and
* the M&V view a utility would have in reality: the comparable-days baseline
  estimated from non-event days, and its error versus the counterfactual.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.domain import (
    CAMPAIGN_OBJECTIVES,
    CHANNEL_ENGAGEMENT_MULTIPLIER,
    MECHANISMS,
    PARTICIPATION_PROBABILITY,
)
from app.models import Campaign, CampaignTarget, Notification
from app.services.baseline import baseline_accuracy, comparable_days_baseline
from app.services.datastore import Snapshot
from app.services.recommendations import generate_recommendations
from app.services.tariffs import merge_params, price_series

RENEWABLE_HOURS = [11, 12, 13, 14]  # simulated hours of abundant solar supply
ADJUSTMENT_HOURS = [9, 10, 11]      # same-day baseline adjustment hours (untouched by DR actions)


class CampaignError(ValueError):
    pass


def suggest_event_days(matrix: pd.DataFrame, n: int = 3, min_history_days: int = 7) -> list[str]:
    """Highest-peak days that have at least `min_history_days` of history before
    them (needed by the comparable-days baseline)."""
    first = matrix.index.min().normalize()
    load = matrix.sum(axis=1)
    daily_peak = load.resample("D").max().sort_values(ascending=False)
    days = [d.date().isoformat() for d in daily_peak.index if d >= first + pd.Timedelta(days=min_history_days)]
    return sorted(days[:n])


def _score_metric(objective: str, summary: dict) -> float:
    if objective == "cost_reduction":
        return summary["savings_month"]
    if objective in {"load_shifting", "off_peak_increase", "renewable_utilization"}:
        return summary["energy_shifted_kwh_month"] / 30.0
    return summary["peak_reduction_kw"]


def _channel(customer: dict) -> str:
    ch = customer.get("preferred_channel") or "web_portal"
    if ch == "in_home_display" and not customer.get("has_in_home_display"):
        return "web_portal"
    return ch


def _message(campaign: Campaign, customer: dict, recs: list[dict], segment: str) -> tuple[str, str]:
    window = f"{campaign.window_start_hour:02d}:00-{campaign.window_end_hour:02d}:00"
    days = ", ".join(pd.Timestamp(d).strftime("%a %d %b") for d in campaign.event_dates)
    top = recs[0] if recs else None
    incentive = {
        "ptr": f"You earn {campaign.incentive_value:.2f} EUR for every kWh you reduce below your usual "
               f"consumption during the event." if campaign.incentive_value else "",
        "cpp": f"During the event the price will be {campaign.incentive_value:.2f} EUR/kWh – acting now "
               f"protects your bill." if campaign.incentive_value else "",
        "tou": "Your Time-of-Use tariff makes these hours the most expensive of the day.",
        "information_only": "Your help keeps the grid reliable during its busiest hours.",
    }[campaign.mechanism]
    title = f"Peak alert {days}, {window}" if campaign.objective == "peak_reduction" else f"Energy tip: {campaign.name}"
    if top:
        body = (f"Hello {customer['id']}, high demand is expected on {days} between {window}. "
                f"Suggested action for your home/site: {top['action']} "
                f"Estimated effect: {top['peak_reduction_kw']:.2f} kW less during the event"
                f"{'' if top['savings_month'] <= 0 else f', about {top['savings_month']:.2f} EUR per month on a ToU tariff'}. "
                f"{incentive} (Selected because your profile is '{segment}'.)")
    else:
        body = f"High demand is expected on {days} between {window}. {incentive}"
    return title, body


def create_campaign(db: Session, snap: Snapshot, latest_run, payload: dict, seed: int) -> Campaign:
    if payload["mechanism"] not in MECHANISMS:
        raise CampaignError(f"Unknown mechanism '{payload['mechanism']}'")
    if payload["objective"] not in CAMPAIGN_OBJECTIVES:
        raise CampaignError(f"Unknown objective '{payload['objective']}'")
    start, end = payload["window_start_hour"], payload["window_end_hour"]
    if not (0 <= start < end <= 24) or end - start > 8:
        raise CampaignError("The event window must satisfy 0 <= start < end <= 24 and last at most 8 hours")
    if latest_run is None:
        raise CampaignError("Run the segmentation before creating a campaign")
    labels = {a.segment_label for a in latest_run.assignments}
    unknown = [s for s in payload["target_segments"] if s not in labels]
    if unknown or not payload["target_segments"]:
        raise CampaignError(f"Unknown or empty target segment(s): {unknown or '[]'}")
    days = sorted({pd.Timestamp(d).normalize() for d in payload["event_dates"]})
    available = set(snap.matrix.index.normalize())
    if not days or any(d not in available for d in days):
        raise CampaignError("Every event date must be inside the dataset period")
    if days[0] == min(available):
        raise CampaignError("The first day of the dataset cannot be an event day (no history for the baseline)")

    campaign = Campaign(
        name=payload["name"], objective=payload["objective"], mechanism=payload["mechanism"],
        incentive_value=payload.get("incentive_value"), target_segments=payload["target_segments"],
        window_start_hour=start, window_end_hour=end, event_dates=[d.date().isoformat() for d in days],
        max_customers=payload["max_customers"], status="draft", seed=seed,
    )
    db.add(campaign)
    db.flush()
    _target(db, snap, latest_run, campaign)
    db.commit()
    db.refresh(campaign)
    return campaign


def _target(db: Session, snap: Snapshot, run, campaign: Campaign) -> None:
    window = list(range(campaign.window_start_hour, campaign.window_end_hour))
    seg_of = {a.customer_id: a.segment_label for a in run.assignments}
    customers = snap.customers.set_index("id")
    candidates = []
    for cid, seg in seg_of.items():
        if seg not in campaign.target_segments or cid not in customers.index:
            continue
        cust = {"id": cid, **customers.loc[cid].to_dict()}
        if not cust.get("consent_dr_programs"):
            continue  # opt-in respected (IEA 2016 p.158)
        reco = generate_recommendations(cust, snap.matrix[cid], snap.temperature, window=window)
        summary = reco["summary"]
        if summary["peak_reduction_kw"] < 0.05:
            continue
        channel = _channel(cust)
        p = min(0.95, PARTICIPATION_PROBABILITY[campaign.mechanism] * CHANNEL_ENGAGEMENT_MULTIPLIER[channel])
        score = _score_metric(campaign.objective, summary) * p
        candidates.append((score, cid, seg, summary, reco["recommendations"], channel, p, cust))
    candidates.sort(key=lambda c: c[0], reverse=True)
    for score, cid, seg, summary, recs, channel, p, cust in candidates[: campaign.max_customers]:
        db.add(CampaignTarget(
            campaign_id=campaign.id, customer_id=cid, segment_label=seg, priority_score=round(score, 4),
            expected_reduction_kw=summary["peak_reduction_kw"], participation_probability=round(p, 3),
            channel=channel, recommendations=recs[:3],
        ))
        title, body = _message(campaign, cust, recs, seg)
        db.add(Notification(campaign_id=campaign.id, customer_id=cid, channel=channel, title=title, message=body))
    campaign.status = "targeted"


def _apply_recommendations(day: np.ndarray, recs: list[dict], intensity: float, window: list[int],
                           recovery: list[int]) -> tuple[np.ndarray, float, float]:
    """Modify one customer's 24-h event-day load. Returns (new, shifted, avoided)."""
    new = day.copy()
    base = float(np.quantile(day, 0.05))
    shifted_total = avoided_total = 0.0
    for r in recs:
        if r["type"] == "peak_staggering":
            h = window[int(np.argmax(new[window]))]
            amount = min(r["peak_reduction_kw"] * intensity, 0.5 * max(0.0, new[h] - base))
            others = [x for x in window if x != h]
            if amount > 0 and others:
                new[h] -= amount
                new[others] += amount / len(others)
            continue
        # recommendations were generated for this window; standby applies to all hours
        hours = list(range(24)) if r["from_window"] == "all hours" else window
        shift = r["energy_shifted_kwh_day"] * intensity
        avoid = r["energy_avoided_kwh_day"] * intensity
        room = np.clip(new[hours] - base, 0, None) * 0.8
        total_room = room.sum()
        want = min(shift + avoid, total_room)
        if want <= 0:
            continue
        remove = room / total_room * want
        new[hours] -= remove
        ratio_shift = shift / (shift + avoid) if shift + avoid > 0 else 0.0
        moved = want * ratio_shift
        target = recovery
        if r["rule"] == "ac_peak_moderation":
            target = [14, 15, 16]
        elif r["rule"] == "back_of_house_shift":
            target = [h for h in range(9, 17) if h not in window]
        target = [h for h in target if h not in window] or recovery
        new[target] += moved / len(target)
        shifted_total += moved
        avoided_total += want - moved
    return new, shifted_total, avoided_total


def simulate_campaign(db: Session, snap: Snapshot, campaign: Campaign, run, params: dict | None = None) -> dict:
    if not campaign.targets:
        raise CampaignError("This campaign has no eligible targeted customer")
    params = merge_params(params)
    rng = np.random.default_rng(campaign.seed + campaign.id)
    window = list(range(campaign.window_start_hour, campaign.window_end_hour))
    recovery = RENEWABLE_HOURS if campaign.objective == "renewable_utilization" else [22, 23, 0, 1, 2, 3, 4, 5]
    events = [pd.Timestamp(d) for d in campaign.event_dates]
    cf = snap.matrix  # counterfactual: the unmodified data
    sim = cf.copy()
    day_index = {d: np.where(cf.index.normalize() == d)[0] for d in events}

    # mechanism prices (for bills)
    mech_tariff = {"information_only": "flat", "tou": "tou", "cpp": "cpp", "ptr": "ptr"}[campaign.mechanism]
    if campaign.mechanism == "cpp" and campaign.incentive_value:
        params["cpp"]["critical"] = float(campaign.incentive_value)
    if campaign.mechanism == "ptr" and campaign.incentive_value:
        params["ptr"]["rebate"] = float(campaign.incentive_value)
    prices = price_series(mech_tariff, cf.index, params, campaign.event_dates, window, cf.sum(axis=1))

    targets_out = []
    for t in sorted(campaign.targets, key=lambda x: x.customer_id):
        participated = bool(rng.random() < t.participation_probability)
        intensity = float(rng.uniform(0.6, 1.0)) if participated else 0.0
        shifted = avoided = 0.0
        if participated:
            col = sim.columns.get_loc(t.customer_id)
            for d in events:
                idx = day_index[d]
                new, s, a = _apply_recommendations(cf.iloc[idx, col].to_numpy(), t.recommendations, intensity,
                                                   window, recovery)
                sim.iloc[idx, col] = new
                shifted += s
                avoided += a
        t.participated = participated
        t.response_intensity = round(intensity, 3)
        targets_out.append((t, shifted, avoided))

    target_ids = [t.customer_id for t, _, _ in targets_out]
    participant_ids = [t.customer_id for t, _, _ in targets_out if t.participated]
    event_mask = cf.index.normalize().isin(events)
    win_mask = event_mask & np.isin(cf.index.hour, window)

    # ---------- per-target results incl. M&V baseline -------------------------------
    seg_rows = []
    for t, s, a in targets_out:
        c_cf, c_sim = cf[t.customer_id], sim[t.customer_id]
        est_red = true_red = rebate = 0.0
        base_est_window = cf_window = 0.0
        for d in events:
            b = comparable_days_baseline(c_cf, d, exclude_days=campaign.event_dates)["baseline"]
            day_sim = c_sim[c_sim.index.normalize() == d].to_numpy()
            day_cf = c_cf[c_cf.index.normalize() == d].to_numpy()
            base_est_window += b[window].sum()
            cf_window += day_cf[window].sum()
            est_red += float((b[window] - day_sim[window]).sum())
            true_red += float((day_cf[window] - day_sim[window]).sum())
            if campaign.mechanism == "ptr":
                rebate += float(np.clip(b[window] - day_sim[window], 0, None).sum()) * params["ptr"]["rebate"]
        bill_before = float((c_cf[event_mask] * prices[event_mask]).sum())
        bill_after = float((c_sim[event_mask] * prices[event_mask]).sum()) - rebate
        t.result = {
            "window_reduction_true_kwh": round(true_red, 3),
            "window_reduction_measured_kwh": round(est_red, 3),
            "baseline_estimated_window_kwh": round(base_est_window, 3),
            "counterfactual_window_kwh": round(cf_window, 3),
            "energy_shifted_kwh": round(s, 3),
            "energy_avoided_kwh": round(a, 3),
            "bill_event_days_before": round(bill_before, 2),
            "bill_event_days_after": round(bill_after, 2),
            "rebate": round(rebate, 2),
            "savings": round(bill_before - bill_after, 2),
        }
        seg_rows.append({"segment": t.segment_label, "participated": t.participated, **t.result})

    # ---------- portfolio results ----------------------------------------------------
    port_cf, port_sim = cf.sum(axis=1), sim.sum(axis=1)
    total_cf = float(port_cf[event_mask].sum())
    total_sim = float(port_sim[event_mask].sum())
    diff = (sim - cf)[event_mask]
    shifted_series = float(diff[~np.isin(diff.index.hour, window)].clip(lower=0).sum().sum())
    peak_before = float(port_cf[event_mask].max())
    peak_after = float(port_sim[event_mask].max())
    part_cf = cf[participant_ids].sum(axis=1) if participant_ids else port_cf * 0
    part_sim = sim[participant_ids].sum(axis=1) if participant_ids else port_cf * 0

    # M&V baseline for the participants' aggregate (comparable days)
    # Two variants: unadjusted, and with a same-day adjustment computed on
    # morning hours that the DR actions do not touch (capped at +/-20 %).
    adj_hours = [h for h in ADJUSTMENT_HOURS if h < min(window) and h not in (14, 15, 16)] or None
    est_profiles, adj_profiles, cf_profiles, sim_profiles, acc, acc_adj = [], [], [], [], [], []
    for d in events:
        b = comparable_days_baseline(part_cf, d, exclude_days=campaign.event_dates)["baseline"]
        # adjustment factor is computed on the post-DR (observed) series, as in reality
        b_adj = comparable_days_baseline(part_sim, d, exclude_days=campaign.event_dates,
                                         adjustment_hours=adj_hours)["baseline"] if adj_hours else b
        day_cf = part_cf[part_cf.index.normalize() == d].to_numpy()
        est_profiles.append(b)
        adj_profiles.append(b_adj)
        cf_profiles.append(day_cf)
        sim_profiles.append(part_sim[part_sim.index.normalize() == d].to_numpy())
        acc.append(baseline_accuracy(b, day_cf, window))
        acc_adj.append(baseline_accuracy(b_adj, day_cf, window))
    seg_df = pd.DataFrame(seg_rows)
    segments = []
    for seg, g in seg_df.groupby("segment"):
        p = g[g["participated"]]
        segments.append({
            "segment": seg,
            "targeted": int(len(g)),
            "participants": int(len(p)),
            "participation_rate": round(len(p) / len(g), 3),
            "window_reduction_kwh": round(float(g["window_reduction_true_kwh"].sum()), 2),
            "avg_reduction_kw_per_participant": round(
                float(p["window_reduction_true_kwh"].sum()) / (len(p) * len(events) * len(window)), 3) if len(p) else 0.0,
            "energy_shifted_kwh": round(float(g["energy_shifted_kwh"].sum()), 2),
            "energy_avoided_kwh": round(float(g["energy_avoided_kwh"].sum()), 2),
            "customer_savings": round(float(g["savings"].sum()), 2),
        })
    ptr_cost = float(seg_df["rebate"].sum()) if not seg_df.empty else 0.0
    results = {
        "event_days": campaign.event_dates,
        "window": f"{campaign.window_start_hour:02d}:00-{campaign.window_end_hour:02d}:00",
        "targeted": len(target_ids),
        "participants": len(participant_ids),
        "participation_rate": round(len(participant_ids) / len(target_ids), 3) if target_ids else 0.0,
        "total_baseline_kwh": round(total_cf, 2),
        "total_after_kwh": round(total_sim, 2),
        "peak_before_kw": round(peak_before, 2),
        "peak_after_kw": round(peak_after, 2),
        "peak_reduction_kw": round(peak_before - peak_after, 2),
        "peak_reduction_pct": round(100 * (peak_before - peak_after) / peak_before, 3) if peak_before else 0.0,
        "window_energy_reduction_kwh": round(float((port_cf[win_mask] - port_sim[win_mask]).sum()), 2),
        "energy_avoided_kwh": round(total_cf - total_sim, 2),
        "energy_shifted_kwh": round(shifted_series, 2),
        "customer_savings_total": round(float(seg_df["savings"].sum()), 2) if not seg_df.empty else 0.0,
        "ptr_rebates_paid": round(ptr_cost, 2),
        "segments": segments,
        "portfolio_profiles": [
            {"date": d.date().isoformat(),
             "baseline": [round(float(v), 2) for v in port_cf[port_cf.index.normalize() == d].to_numpy()],
             "after": [round(float(v), 2) for v in port_sim[port_sim.index.normalize() == d].to_numpy()]}
            for d in events
        ],
        "measurement": {
            "method": "Comparable-days baseline (average of the same hour on the 10 previous days of the same "
                      "day type, event days excluded) applied to the participants' aggregate load",
            "participants_window_reduction_true_kwh": round(float((part_cf[win_mask] - part_sim[win_mask]).sum()), 2),
            "participants_window_reduction_measured_kwh": round(float(sum(
                (b[window] - s_[window]).sum() for b, s_ in zip(est_profiles, sim_profiles))), 2),
            "participants_window_reduction_measured_adjusted_kwh": round(float(sum(
                (b[window] - s_[window]).sum() for b, s_ in zip(adj_profiles, sim_profiles))), 2),
            "adjustment_hours": adj_hours,
            "baseline_accuracy_per_event": [{"date": d.date().isoformat(), **a} for d, a in zip(events, acc)],
            "adjusted_baseline_accuracy_per_event": [{"date": d.date().isoformat(), **a}
                                                     for d, a in zip(events, acc_adj)],
            "participant_profiles": [
                {"date": d.date().isoformat(),
                 "estimated_baseline": [round(float(v), 2) for v in b],
                 "adjusted_baseline": [round(float(v), 2) for v in ba],
                 "counterfactual": [round(float(v), 2) for v in c],
                 "after": [round(float(v), 2) for v in s_]}
                for d, b, ba, c, s_ in zip(events, est_profiles, adj_profiles, cf_profiles, sim_profiles)
            ],
        },
        "formulas": {
            "peak_reduction_pct": "(max baseline portfolio load - max post-DR portfolio load) / max baseline load x 100, over event days",
            "energy_avoided_kwh": "sum over event days of (baseline - post-DR) portfolio energy, all hours",
            "energy_shifted_kwh": "sum over event days of the increase of load outside the DR window (post-DR - baseline, positive part)",
            "window_energy_reduction_kwh": "sum over event-window hours of (baseline - post-DR); = shifted + avoided-in-window",
            "participation_rate": "participants / targeted customers",
            "customer_savings": "bill on event days without DR - bill with DR (incl. PTR rebate) under the campaign mechanism",
        },
        "assumptions": [
            f"Participation probability by mechanism: {PARTICIPATION_PROBABILITY} x channel multiplier "
            f"{CHANNEL_ENGAGEMENT_MULTIPLIER} (illustrative)",
            "Participants apply their top-3 recommendations with an intensity drawn uniformly in [0.6, 1.0]",
            "Shifted energy is recovered in off-peak hours (or 11:00-15:00 for the renewable objective)",
            "The baseline of the simulation is the unmodified synthetic load (exact counterfactual)",
        ],
        "simulated": True,
    }
    campaign.results = results
    campaign.status = "simulated"
    db.commit()
    return results
