"""Loading/persisting the meter dataset and an in-process analytical cache.

The database is the system of record. Analytical computations work on a wide
pandas matrix (hours x customers) that is cached in memory and invalidated
whenever the dataset changes.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass

import pandas as pd
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    Campaign,
    CampaignTarget,
    Customer,
    DataQualityReport,
    Measurement,
    Notification,
    SegmentAssignment,
    SegmentationRun,
    WeatherObservation,
)
from app.services.data_generator import generate_dataset, inject_quality_issues
from app.services.features import compute_features
from app.services.preprocessing import clean_measurements

CUSTOMER_COLUMNS = [
    "id", "category", "contracted_power_kw", "has_ev", "has_ac", "has_washing_machine",
    "has_dishwasher", "has_electric_water_heater", "has_flexible_process",
    "has_in_home_display", "preferred_channel", "consent_dr_programs", "generator_profile",
]


@dataclass
class Snapshot:
    matrix: pd.DataFrame          # index: timestamp, columns: customer IDs (kWh/h)
    customers: pd.DataFrame       # one row per customer (column 'id')
    features: pd.DataFrame        # index: customer ID
    temperature: pd.Series | None


class DataStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshot: Snapshot | None = None

    def invalidate(self) -> None:
        with self._lock:
            self._snapshot = None

    def get(self, db: Session) -> Snapshot:
        with self._lock:
            if self._snapshot is None:
                self._snapshot = self._load(db)
            return self._snapshot

    @staticmethod
    def _load(db: Session) -> Snapshot:
        customers = pd.read_sql(select(Customer), db.bind)
        meas = pd.read_sql(
            select(Measurement.customer_id, Measurement.timestamp, Measurement.energy_kwh), db.bind
        )
        if meas.empty:
            matrix = pd.DataFrame()
        else:
            meas["timestamp"] = pd.to_datetime(meas["timestamp"])
            matrix = meas.pivot(index="timestamp", columns="customer_id", values="energy_kwh").sort_index()
            matrix = matrix[sorted(matrix.columns)]
        weather = pd.read_sql(select(WeatherObservation), db.bind)
        temp = None
        if not weather.empty:
            weather["timestamp"] = pd.to_datetime(weather["timestamp"])
            temp = weather.set_index("timestamp")["temperature_c"].sort_index()
        features = compute_features(matrix, customers) if not matrix.empty else pd.DataFrame()
        return Snapshot(matrix=matrix, customers=customers, features=features, temperature=temp)


store = DataStore()


def _clear_all(db: Session) -> None:
    for model in (Notification, CampaignTarget, Campaign, SegmentAssignment, SegmentationRun,
                  Measurement, WeatherObservation, Customer):
        db.execute(delete(model))
    db.commit()


def persist_dataset(db: Session, customers: pd.DataFrame, matrix: pd.DataFrame, imputed: pd.DataFrame,
                    report: dict, source: str, temperature: pd.Series | None = None) -> dict:
    """Replace the current dataset with a cleaned one."""
    _clear_all(db)
    cust = customers.copy()
    for col in CUSTOMER_COLUMNS:
        if col not in cust.columns:
            cust[col] = None
    cust = cust[CUSTOMER_COLUMNS]
    db.execute(insert(Customer), cust.where(cust.notna(), None).to_dict("records"))

    long = matrix.stack().rename("energy_kwh").reset_index()
    long.columns = ["timestamp", "customer_id", "energy_kwh"]
    flags = imputed.stack().reset_index(drop=True)
    long["quality_flag"] = ["imputed" if f else "ok" for f in flags]
    long["timestamp"] = pd.to_datetime(long["timestamp"]).dt.to_pydatetime()
    db.execute(insert(Measurement), long.to_dict("records"))
    if temperature is not None:
        db.execute(insert(WeatherObservation), [
            {"timestamp": ts.to_pydatetime(), "temperature_c": round(float(v), 2)} for ts, v in temperature.items()
        ])
    db.add(DataQualityReport(source=source, report=report))
    db.commit()
    store.invalidate()
    return report


def generate_and_store(db: Session, n_customers: int | None = None, n_days: int | None = None,
                       seed: int | None = None, start_date: str | None = None,
                       write_csv: bool = True) -> dict:
    s = get_settings()
    n_customers = n_customers or s.n_customers
    n_days = n_days or s.n_days
    seed = s.random_seed if seed is None else seed
    start_date = start_date or s.start_date
    ds = generate_dataset(n_customers=n_customers, n_days=n_days, start_date=start_date, seed=seed)
    raw = inject_quality_issues(ds.measurements, seed=seed)
    contracted = dict(zip(ds.customers["id"], ds.customers["contracted_power_kw"]))
    cleaned = clean_measurements(raw, contracted)
    report = {**cleaned.report, "seed": seed, "synthetic": True}
    if write_csv:
        for sub in ("raw", "processed", "generated"):
            (s.data_dir / sub).mkdir(parents=True, exist_ok=True)
        raw.to_csv(s.data_dir / "raw" / "meter_readings_raw.csv", index=False)
        ds.customers.drop(columns=["generator_profile"]).to_csv(s.data_dir / "raw" / "customers.csv", index=False)
        cleaned.matrix.to_csv(s.data_dir / "processed" / "meter_readings_clean_wide.csv")
        ds.temperature.to_csv(s.data_dir / "generated" / "temperature.csv")
    return persist_dataset(db, ds.customers, cleaned.matrix, cleaned.imputed, report, "generated", ds.temperature)


def import_csv(db: Session, readings: pd.DataFrame, customers: pd.DataFrame | None = None) -> dict:
    """Import long-format readings (customer_id,timestamp,energy_kwh[,category])."""
    cleaned = clean_measurements(
        readings,
        dict(zip(customers["id"], customers["contracted_power_kw"])) if customers is not None
        and "contracted_power_kw" in customers.columns else None,
    )
    ids = list(cleaned.matrix.columns)
    if customers is None:
        cat = {}
        if "category" in readings.columns:
            cat = readings.drop_duplicates("customer_id").set_index("customer_id")["category"].astype(str).to_dict()
        customers = pd.DataFrame({
            "id": ids,
            "category": [cat.get(i, "residential") if cat.get(i) in {"residential", "commercial", "industrial"}
                         else "residential" for i in ids],
        })
    customers = customers[customers["id"].astype(str).isin(ids)].copy()
    customers["id"] = customers["id"].astype(str)
    peaks = cleaned.matrix.max()
    if "contracted_power_kw" not in customers.columns:
        customers["contracted_power_kw"] = customers["id"].map(lambda c: round(float(peaks[c]) * 1.25, 1))
    defaults = {"has_ev": False, "has_ac": False, "has_washing_machine": False, "has_dishwasher": False,
                "has_electric_water_heater": False, "has_flexible_process": False,
                "has_in_home_display": False, "preferred_channel": "web_portal",
                "consent_dr_programs": True, "generator_profile": None}
    for k, v in defaults.items():
        if k not in customers.columns:
            customers[k] = v
    report = {**cleaned.report, "synthetic": False}
    return persist_dataset(db, customers, cleaned.matrix, cleaned.imputed, report, "csv_import")
