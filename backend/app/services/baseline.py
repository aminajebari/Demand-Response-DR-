"""Consumption baselines: what a customer *would have consumed* without DR.

IEA (2016, Re-powering Markets, pp.165-166, Fig. 6.6) lists the families of
baseline methods: meter before/after, past consumption, statistical methods
using a similar group of users, and declared consumption. Two are implemented:

1. `comparable_days` ("baseline calculated on past consumption"):
   for each hour, the mean of the same hour over the N most recent
   *comparable* days (same day type: weekday vs weekend) before the event,
   excluding other event days. Variant "high_x_of_y" keeps the X highest-
   consumption days of those N (as in "High 5 of 10" schemes).
   Optional same-day adjustment: the baseline is scaled by the ratio
   actual/baseline measured in the `adjustment_hours` *before* the event
   window, capped to +/- 20 % (limits gaming, cf. IEA p.165 Baltimore case).

2. `control_group` ("statistical methodology using similar load"):
   the participant's comparable-days baseline is scaled by the event-day /
   comparable-days ratio observed on a control group of non-participating
   customers of the same segment.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

MAX_ADJUSTMENT = 0.20


def _daily_frame(series: pd.Series) -> pd.DataFrame:
    """Reshape an hourly series into days x 24."""
    df = series.to_frame("v")
    df["date"] = df.index.normalize()
    df["hour"] = df.index.hour
    return df.pivot(index="date", columns="hour", values="v")


def comparable_days(day: pd.Timestamp, available: pd.DatetimeIndex, n_days: int,
                    exclude: set[date] | None = None) -> list[pd.Timestamp]:
    exclude = exclude or set()
    is_we = day.dayofweek >= 5
    prior = [d for d in available if d < day and (d.dayofweek >= 5) == is_we and d.date() not in exclude]
    prior = sorted(prior, reverse=True)[:n_days]
    if len(prior) < 2:  # not enough history: fall back to any prior days, then any other days
        prior = sorted([d for d in available if d < day and d.date() not in exclude], reverse=True)[:n_days]
    if len(prior) < 2:
        prior = [d for d in available if d != day and d.date() not in exclude][:n_days]
    return prior


def comparable_days_baseline(series: pd.Series, event_day: date | str, n_days: int = 10,
                             method: str = "average", high_x: int = 5,
                             exclude_days: list | None = None,
                             adjustment_hours: list[int] | None = None) -> dict:
    """Baseline for one customer (or an aggregate) for one event day.

    Returns a dict with the 24-value baseline, the days used and the
    adjustment factor applied.
    """
    daily = _daily_frame(series)
    day = pd.Timestamp(event_day).normalize()
    if day not in daily.index:
        raise KeyError(f"{day.date()} is outside the dataset")
    exclude = {pd.Timestamp(d).date() for d in (exclude_days or [])}
    exclude.discard(day.date())
    used = comparable_days(day, daily.index, n_days, exclude)
    hist = daily.loc[used]
    if method == "high_x_of_y" and len(hist) > high_x:
        top = hist.sum(axis=1).sort_values(ascending=False).index[:high_x]
        hist = hist.loc[top]
        used = list(top)
    elif method not in {"average", "high_x_of_y"}:
        raise ValueError("method must be 'average' or 'high_x_of_y'")
    baseline = hist.mean().to_numpy()
    factor = 1.0
    if adjustment_hours:
        actual_adj = daily.loc[day, adjustment_hours].sum()
        base_adj = baseline[adjustment_hours].sum()
        if base_adj > 0:
            factor = float(np.clip(actual_adj / base_adj, 1 - MAX_ADJUSTMENT, 1 + MAX_ADJUSTMENT))
        baseline = baseline * factor
    return {
        "baseline": baseline,
        "days_used": [d.date().isoformat() for d in used],
        "adjustment_factor": round(factor, 4),
        "method": method,
    }


def control_group_factor(matrix: pd.DataFrame, control_ids: list[str], event_day, window: list[int],
                         n_days: int = 10, exclude_days: list | None = None) -> float:
    """Event-day / comparable-days ratio of the control group in the window."""
    if not control_ids:
        return 1.0
    agg = matrix[control_ids].sum(axis=1)
    b = comparable_days_baseline(agg, event_day, n_days=n_days, exclude_days=exclude_days)
    daily = _daily_frame(agg)
    actual = daily.loc[pd.Timestamp(event_day).normalize(), window].sum()
    base = b["baseline"][window].sum()
    return float(actual / base) if base > 0 else 1.0


def baseline_accuracy(baseline: np.ndarray, truth: np.ndarray, window: list[int]) -> dict:
    """Error of a baseline against a known counterfactual (simulation only)."""
    b, t = np.asarray(baseline)[window], np.asarray(truth)[window]
    err = b - t
    denom = t.sum()
    return {
        "bias_kwh": round(float(err.sum()), 3),
        "bias_pct": round(float(100 * err.sum() / denom), 2) if denom else None,
        "mae_kwh": round(float(np.abs(err).mean()), 3),
    }
