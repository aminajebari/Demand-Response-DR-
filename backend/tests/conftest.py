"""Test configuration: every test session uses its own temporary SQLite DB."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="dr_tests_"))
os.environ["DR_DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["DR_DATA_DIR"] = str(_TMP / "data")
os.environ["DR_API_KEY"] = ""
os.environ["DR_AUTO_SEED"] = "true"

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from app.services.data_generator import generate_dataset  # noqa: E402
from app.services.features import compute_features  # noqa: E402


@pytest.fixture(scope="session")
def small_dataset():
    """40 customers x 21 days: fast enough for unit tests."""
    return generate_dataset(n_customers=40, n_days=21, seed=7)


@pytest.fixture(scope="session")
def small_matrix(small_dataset):
    return small_dataset.measurements.pivot(index="timestamp", columns="customer_id", values="energy_kwh")


@pytest.fixture(scope="session")
def small_features(small_dataset, small_matrix):
    return compute_features(small_matrix, small_dataset.customers)


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def hourly_index(days: int, start: str = "2026-07-01") -> pd.DatetimeIndex:
    return pd.date_range(start, periods=24 * days, freq="h")
