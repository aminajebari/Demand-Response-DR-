"""Data tests: generation, missing data, invalid measurements, units, integrity."""
import numpy as np
import pandas as pd
import pytest

from app.services.data_generator import generate_dataset, inject_quality_issues
from app.services.preprocessing import DataValidationError, clean_measurements, time_series_integrity
from tests.conftest import hourly_index


def test_generation_meets_minimum_size():
    ds = generate_dataset()  # defaults: 100 customers, 30 days
    assert ds.customers["id"].nunique() == 100
    assert len(ds.measurements) == 100 * 30 * 24
    assert set(ds.customers["category"]) == {"residential", "commercial", "industrial"}


def test_generation_is_reproducible(small_dataset):
    again = generate_dataset(n_customers=40, n_days=21, seed=7)
    pd.testing.assert_frame_equal(again.measurements, small_dataset.measurements)
    other = generate_dataset(n_customers=40, n_days=21, seed=8)
    assert not other.measurements["energy_kwh"].equals(small_dataset.measurements["energy_kwh"])


def test_units_and_physical_plausibility(small_dataset, small_matrix):
    assert (small_matrix.to_numpy() > 0).all(), "hourly energy (kWh) must be positive"
    cust = small_dataset.customers.set_index("id")
    # hourly kWh never exceeds the contracted power in kW (1 h x kW = kWh)
    assert (small_matrix.max() <= cust.loc[small_matrix.columns, "contracted_power_kw"]).all()
    # daily residential energy in a realistic household range (kWh/day)
    res = cust.index[cust["category"] == "residential"]
    daily = small_matrix[res].resample("D").sum().mean()
    assert daily.between(1, 60).all()


def test_weekday_weekend_variation(small_dataset, small_matrix):
    cust = small_dataset.customers.set_index("id")
    offices = cust.index[cust["generator_profile"] == "office"]
    daily = small_matrix[offices].resample("D").sum()
    we = daily.index.dayofweek >= 5
    assert (daily[we].mean() < 0.5 * daily[~we].mean()).all()


def test_missing_values_are_imputed_and_flagged(small_dataset):
    raw = inject_quality_issues(small_dataset.measurements, seed=1, missing_rate=0.01, n_negative=0, n_spikes=0)
    n_missing = int(raw["energy_kwh"].isna().sum())
    res = clean_measurements(raw)
    assert n_missing > 0
    assert res.report["missing_values"] == n_missing
    assert not res.matrix.isna().to_numpy().any()
    assert int(res.imputed.to_numpy().sum()) == n_missing


def test_short_gap_linear_interpolation():
    idx = hourly_index(2)
    vals = np.arange(1, 49, dtype=float)
    vals[10:12] = np.nan
    long = pd.DataFrame({"customer_id": "X", "timestamp": idx, "energy_kwh": vals})
    res = clean_measurements(long)
    assert res.matrix["X"].iloc[10] == pytest.approx(11.0)
    assert res.matrix["X"].iloc[11] == pytest.approx(12.0)


def test_invalid_measurements_are_removed():
    idx = hourly_index(3)
    vals = [1.0] * 72
    vals[5] = -2.0      # negative
    vals[30] = 500.0    # spike (> 20 x median)
    vals[40] = "abc"    # non-numeric
    long = pd.DataFrame({"customer_id": "X", "timestamp": idx, "energy_kwh": vals})
    long = pd.concat([long, long.iloc[[0]]])  # duplicate row
    res = clean_measurements(long)
    r = res.report
    assert r["negative_values"] == 1 and r["outliers_removed"] == 1
    assert r["non_numeric_values"] == 1 and r["duplicate_rows"] == 1
    assert (res.matrix["X"] > 0).all() and res.matrix["X"].max() < 2


def test_missing_hours_are_reindexed():
    idx = hourly_index(2).delete([5, 6])
    long = pd.DataFrame({"customer_id": "X", "timestamp": idx, "energy_kwh": 1.0})
    res = clean_measurements(long)
    assert len(res.matrix) == 48
    assert time_series_integrity(res.matrix)["hourly"]


def test_time_series_integrity(small_matrix):
    integ = time_series_integrity(small_matrix)
    assert all(integ.values()), integ


def test_schema_validation():
    with pytest.raises(DataValidationError):
        clean_measurements(pd.DataFrame({"customer_id": ["a"], "energy_kwh": [1.0]}))
    with pytest.raises(DataValidationError):
        clean_measurements(pd.DataFrame(columns=["customer_id", "timestamp", "energy_kwh"]))


def test_cleaning_keeps_legitimate_peaks_and_removes_injected_spikes():
    """Regression: EV-charging peaks of low-median households must not be removed."""
    ds = generate_dataset(seed=42)
    raw = inject_quality_issues(ds.measurements, seed=42)
    contracted = dict(zip(ds.customers["id"], ds.customers["contracted_power_kw"]))
    res = clean_measurements(raw, contracted)
    truth = ds.measurements.pivot(index="timestamp", columns="customer_id", values="energy_kwh")
    assert res.report["outliers_removed"] == 4  # exactly the injected spikes
    ev = ds.customers.loc[ds.customers["generator_profile"] == "ev_owner", "id"]
    # the EV owners' maximum (charging) readings survive cleaning
    assert np.allclose(res.matrix[ev].max(), truth[ev].max())
