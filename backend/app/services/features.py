"""Feature engineering and flexibility estimation.

All features are computed from hourly meter data only (no extra hardware):
this is what a utility can derive from existing smart-meter history.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.domain import (
    DAYTIME_HOURS,
    EVENING_HOURS,
    FLEX_APPLIANCE_BONUS,
    FLEX_BASE_FRACTION,
    FLEX_MAX_FRACTION,
    NIGHT_HOURS,
    OFF_PEAK_HOURS,
    PEAK_HOURS,
)

# Features used by K-Means (documented in the technical report)
CLUSTERING_FEATURES = [
    "log_avg_kw",
    "log_max_kw",
    "peak_offpeak_ratio",
    "cv",
    "evening_share",
    "daytime_share",
    "night_share",
    "weekend_ratio",
    "flex_share",
]

FEATURE_DESCRIPTIONS = {
    "avg_kw": "Mean hourly consumption (kWh/h = kW)",
    "max_kw": "Maximum hourly consumption (kW)",
    "log_avg_kw": "log10 of mean hourly consumption – compresses the residential/industrial scale gap",
    "log_max_kw": "log10 of maximum hourly consumption",
    "daily_kwh": "Average daily energy (kWh/day)",
    "peak_kwh_share": "Share of energy consumed in ToU peak hours 17-22",
    "offpeak_kwh_share": "Share of energy consumed in ToU off-peak hours 22-07",
    "peak_offpeak_ratio": "Mean kW in peak hours / mean kW in off-peak hours",
    "cv": "Coefficient of variation of hourly consumption (std/mean)",
    "evening_share": "Share of energy consumed 18:00-24:00",
    "daytime_share": "Share of energy consumed 08:00-18:00",
    "night_share": "Share of energy consumed 00:00-06:00",
    "weekend_ratio": "Mean weekend daily energy / mean weekday daily energy",
    "load_factor": "Mean kW / maximum kW",
    "baseload_kw": "5th percentile of hourly consumption (always-on load)",
    "flex_kw": "Estimated behaviourally flexible load in peak hours (kW)",
    "flex_share": "flex_kw / mean peak-hour load",
    "shiftable_kwh_day": "Estimated flexible energy per day in peak hours (kWh)",
}


def routine_profile(matrix: pd.DataFrame, quantile: float = 0.2) -> pd.DataFrame:
    """Per-customer 'routine' level by hour of day (low quantile across days).

    Load above this routine level is treated as *discretionary* – the part of
    consumption that varies from day to day and that behaviour can influence.
    """
    return matrix.groupby(matrix.index.hour).quantile(quantile)


def flexible_fraction(customer: dict) -> float:
    frac = FLEX_BASE_FRACTION.get(customer.get("category", "residential"), 0.1)
    for flag, bonus in FLEX_APPLIANCE_BONUS.items():
        if customer.get(flag):
            frac += bonus
    return float(min(frac, FLEX_MAX_FRACTION))


def compute_features(matrix: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    """Return one row of features per customer (index = customer ID)."""
    if matrix.empty:
        return pd.DataFrame(columns=list(FEATURE_DESCRIPTIONS))
    idx = matrix.index
    hours = idx.hour
    weekend = idx.dayofweek >= 5
    total = matrix.sum()
    total_safe = total.replace(0, np.nan)

    peak_mask = np.isin(hours, PEAK_HOURS)
    off_mask = np.isin(hours, OFF_PEAK_HOURS)
    feats = pd.DataFrame(index=matrix.columns)
    feats["avg_kw"] = matrix.mean()
    feats["max_kw"] = matrix.max()
    feats["log_avg_kw"] = np.log10(feats["avg_kw"].clip(lower=1e-3))
    feats["log_max_kw"] = np.log10(feats["max_kw"].clip(lower=1e-3))
    n_days = max(1, len(idx) / 24)
    feats["daily_kwh"] = total / n_days
    feats["peak_kwh_share"] = matrix[peak_mask].sum() / total_safe
    feats["offpeak_kwh_share"] = matrix[off_mask].sum() / total_safe
    feats["peak_offpeak_ratio"] = matrix[peak_mask].mean() / matrix[off_mask].mean().replace(0, np.nan)
    feats["cv"] = matrix.std() / feats["avg_kw"].replace(0, np.nan)
    feats["evening_share"] = matrix[np.isin(hours, EVENING_HOURS)].sum() / total_safe
    feats["daytime_share"] = matrix[np.isin(hours, DAYTIME_HOURS)].sum() / total_safe
    feats["night_share"] = matrix[np.isin(hours, NIGHT_HOURS)].sum() / total_safe
    daily = matrix.resample("D").sum()
    d_we = daily.index.dayofweek >= 5
    if d_we.any() and (~d_we).any():
        feats["weekend_ratio"] = daily[d_we].mean() / daily[~d_we].mean().replace(0, np.nan)
    else:
        feats["weekend_ratio"] = 1.0
    feats["load_factor"] = feats["avg_kw"] / feats["max_kw"].replace(0, np.nan)
    feats["baseload_kw"] = matrix.quantile(0.05)

    # Flexibility = assumed behavioural fraction x (peak-hour load above the
    # always-on base load). Only load above the base load can be influenced by
    # behaviour; the fraction depends on category and declared appliances.
    peak_load_kw = matrix[peak_mask].mean().replace(0, np.nan)
    above_base_kw = (peak_load_kw - feats["baseload_kw"]).clip(lower=0)
    cust = customers.set_index("id") if "id" in customers.columns else customers
    fractions = pd.Series(
        {cid: flexible_fraction(cust.loc[cid].to_dict()) if cid in cust.index else 0.1 for cid in matrix.columns}
    )
    feats["flex_kw"] = above_base_kw * fractions
    feats["flex_share"] = feats["flex_kw"] / peak_load_kw
    feats["shiftable_kwh_day"] = feats["flex_kw"] * len(PEAK_HOURS)
    feats["flexible_fraction_assumed"] = fractions
    return feats.fillna(0.0).round(5)


def system_load(matrix: pd.DataFrame) -> pd.Series:
    return matrix.sum(axis=1)


def detect_peak_window(matrix: pd.DataFrame, width: int = 4) -> dict:
    """Find the contiguous window of `width` hours with the highest average
    system load (on the mean daily profile), plus the highest-load days."""
    load = system_load(matrix)
    profile = load.groupby(load.index.hour).mean()
    best_start, best_val = 0, -np.inf
    for start in range(0, 24 - width + 1):
        val = profile.iloc[start:start + width].mean()
        if val > best_val:
            best_start, best_val = start, val
    daily_peak = load.resample("D").max().sort_values(ascending=False)
    threshold = float(load.quantile(0.95))
    return {
        "window_start_hour": int(best_start),
        "window_end_hour": int(best_start + width),
        "window_mean_kw": round(float(best_val), 2),
        "peak_hour_of_day": int(profile.idxmax()),
        "system_peak_kw": round(float(load.max()), 2),
        "system_peak_timestamp": load.idxmax().isoformat(),
        "p95_threshold_kw": round(threshold, 2),
        "hours_above_p95": int((load > threshold).sum()),
        "top_peak_days": [
            {"date": d.date().isoformat(), "peak_kw": round(float(v), 2)} for d, v in daily_peak.head(5).items()
        ],
    }
