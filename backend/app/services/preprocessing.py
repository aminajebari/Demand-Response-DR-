"""Validation, cleaning and missing-value handling of hourly meter data.

Input format (long): columns `customer_id`, `timestamp`, `energy_kwh`.
Output: a wide matrix (index = hourly timestamps, columns = customer IDs),
a boolean matrix of imputed cells and a JSON-serialisable quality report.

Cleaning rules (documented in the technical report):
1. Non-numeric values are coerced to NaN.
2. Duplicate (customer_id, timestamp) rows: first occurrence is kept.
3. Timestamps are floored to the hour; the series is re-indexed to a complete
   hourly range so that missing hours become explicit NaN.
4. Physically invalid readings become NaN: negative energy; energy above
   1.5 x the customer's contracted power when it is known; otherwise above
   max(20 x median, 3 x 99th percentile) of the customer's readings.
5. Gaps of up to 3 consecutive hours: linear interpolation.
6. Longer gaps: mean of the same customer, same hour of day and same day
   type (weekday / weekend).
7. Every imputed value is flagged (`quality_flag = imputed`).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["customer_id", "timestamp", "energy_kwh"]
MAX_INTERPOLATION_GAP = 3


class DataValidationError(ValueError):
    """Raised when the input cannot be interpreted at all."""


@dataclass
class CleanResult:
    matrix: pd.DataFrame
    imputed: pd.DataFrame
    report: dict


def validate_schema(df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError(f"Missing required column(s): {', '.join(missing)}")
    if df.empty:
        raise DataValidationError("The dataset is empty")


def clean_measurements(long: pd.DataFrame, contracted_kw: dict[str, float] | None = None) -> CleanResult:
    validate_schema(long)
    df = long[REQUIRED_COLUMNS].copy()
    report: dict = {"input_rows": int(len(df))}

    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    ts = pd.to_datetime(df["timestamp"], errors="coerce")
    report["invalid_timestamps"] = int(ts.isna().sum())
    df["timestamp"] = ts.dt.floor("h")
    df = df.dropna(subset=["timestamp"])
    if df.empty:
        raise DataValidationError("No valid timestamp could be parsed")

    values = pd.to_numeric(df["energy_kwh"], errors="coerce")
    report["non_numeric_values"] = int(values.isna().sum() - df["energy_kwh"].isna().sum())
    report["missing_values"] = int(df["energy_kwh"].isna().sum())
    df["energy_kwh"] = values

    dup = df.duplicated(subset=["customer_id", "timestamp"], keep="first")
    report["duplicate_rows"] = int(dup.sum())
    df = df[~dup]

    report["negative_values"] = int((df["energy_kwh"] < 0).sum())
    df.loc[df["energy_kwh"] < 0, "energy_kwh"] = np.nan

    matrix = df.pivot(index="timestamp", columns="customer_id", values="energy_kwh").sort_index()
    full_index = pd.date_range(matrix.index.min(), matrix.index.max(), freq="h")
    report["missing_hours_in_series"] = int((len(full_index) - len(matrix.index)) * matrix.shape[1])
    matrix = matrix.reindex(full_index)
    matrix.index.name = "timestamp"

    # Outliers / spikes. Physical limit when the contracted power is known;
    # otherwise a robust statistical limit. (A pure "20 x median" rule removed
    # legitimate EV-charging peaks of low-median households – see dev log.)
    stat_limit = np.maximum(matrix.median(skipna=True) * 20, matrix.quantile(0.99) * 3)
    stat_limit = stat_limit.where(stat_limit > 0, np.inf)
    if contracted_kw:
        limit = pd.Series({c: contracted_kw[c] * 1.5 if c in contracted_kw else stat_limit[c]
                           for c in matrix.columns})
    else:
        limit = stat_limit
    outliers = matrix.gt(limit, axis=1)
    report["outliers_removed"] = int(outliers.to_numpy().sum())
    matrix = matrix.mask(outliers)

    to_fill = matrix.isna()
    report["cells_to_impute"] = int(to_fill.to_numpy().sum())

    # Short gaps: linear interpolation (limit 3 h, inside the series only)
    filled = matrix.interpolate(method="linear", limit=MAX_INTERPOLATION_GAP, limit_area="inside")
    # Long gaps / edges: same customer, same hour, same day type
    if filled.isna().to_numpy().any():
        key_hour = filled.index.hour
        key_we = filled.index.dayofweek >= 5
        profile = filled.groupby([key_we, key_hour]).transform("mean")
        filled = filled.fillna(profile)
        filled = filled.fillna(filled.mean())  # last resort: customer mean
        filled = filled.fillna(0.0)
    imputed = to_fill & filled.notna()

    report.update({
        "customers": int(filled.shape[1]),
        "hours": int(filled.shape[0]),
        "start": filled.index.min().isoformat(),
        "end": filled.index.max().isoformat(),
        "output_cells": int(filled.size),
        "imputed_cells": int(imputed.to_numpy().sum()),
        "imputed_share_pct": round(100 * float(imputed.to_numpy().mean()), 3),
        "unit": "kWh per hour (= average kW)",
        "rules": [
            "negative readings set to missing",
            "readings > 1.5 x contracted power (or, if unknown, > max(20 x median, 3 x P99)) set to missing",
            f"gaps <= {MAX_INTERPOLATION_GAP} h linearly interpolated",
            "longer gaps filled with same-hour, same-day-type customer mean",
        ],
    })
    return CleanResult(matrix=filled.round(4), imputed=imputed, report=report)


def time_series_integrity(matrix: pd.DataFrame) -> dict:
    """Checks used by tests and by the quality endpoint."""
    idx = matrix.index
    diffs = pd.Series(idx[1:] - idx[:-1])
    return {
        "monotonic": bool(idx.is_monotonic_increasing),
        "unique": bool(idx.is_unique),
        "hourly": bool((diffs == pd.Timedelta(hours=1)).all()) if len(diffs) else True,
        "no_missing": bool(not matrix.isna().to_numpy().any()),
        "non_negative": bool((matrix.to_numpy() >= 0).all()),
        "whole_days": bool(len(idx) % 24 == 0 and (len(idx) == 0 or idx[0].hour == 0)),
    }
