"""Application configuration.

All settings are read from environment variables (optionally loaded from a
`.env` file at the repository root) so that no secret or deployment-specific
value is hard-coded. See `.env.example` for the documented list.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

# backend/app/core/config.py -> parents[3] is the repository root
REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines) to avoid an extra dependency.

    Existing environment variables always take precedence.
    """
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _opt_float(name: str) -> float | None:
    value = os.getenv(name, "").strip()
    return float(value) if value else None


@dataclass(frozen=True)
class Settings:
    app_name: str = "Demand Response Management Platform"
    version: str = "1.0.0"
    database_url: str = ""
    # When set, every state-changing request (POST/PUT/DELETE) must carry the
    # header `X-API-Key: <value>`. Empty = open demo mode (documented).
    api_key: str = ""
    cors_origins: list[str] = field(default_factory=list)
    random_seed: int = 42
    n_customers: int = 100
    n_days: int = 30
    start_date: str = "2026-07-01"
    auto_seed: bool = True
    # Emission factor (kg CO2 per kWh) for *avoided* energy. Left empty by
    # default because no documented grid factor is provided by the sources.
    emission_factor_kg_per_kwh: float | None = None
    currency: str = "EUR"
    data_dir: Path = REPO_ROOT / "data"
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"


@lru_cache
def get_settings() -> Settings:
    _load_dotenv(REPO_ROOT / ".env")
    default_db = f"sqlite:///{(REPO_ROOT / 'data' / 'dr_platform.db').as_posix()}"
    origins = os.getenv("DR_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return Settings(
        database_url=os.getenv("DR_DATABASE_URL", default_db),
        api_key=os.getenv("DR_API_KEY", ""),
        cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        random_seed=int(os.getenv("DR_RANDOM_SEED", "42")),
        n_customers=int(os.getenv("DR_N_CUSTOMERS", "100")),
        n_days=int(os.getenv("DR_N_DAYS", "30")),
        start_date=os.getenv("DR_START_DATE", "2026-07-01"),
        auto_seed=os.getenv("DR_AUTO_SEED", "true").lower() in {"1", "true", "yes"},
        emission_factor_kg_per_kwh=_opt_float("DR_EMISSION_FACTOR_KG_PER_KWH"),
        currency=os.getenv("DR_CURRENCY", "EUR"),
        data_dir=Path(os.getenv("DR_DATA_DIR", str(REPO_ROOT / "data"))),
        frontend_dist=Path(os.getenv("DR_FRONTEND_DIST", str(REPO_ROOT / "frontend" / "dist"))),
    )
