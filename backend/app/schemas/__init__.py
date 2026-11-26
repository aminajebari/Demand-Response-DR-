"""Pydantic request schemas (input validation at the API boundary)."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Mechanism = Literal["information_only", "tou", "cpp", "ptr"]
Objective = Literal["peak_reduction", "load_shifting", "off_peak_increase", "cost_reduction", "renewable_utilization"]


class GenerateRequest(BaseModel):
    n_customers: int = Field(100, ge=10, le=1000)
    n_days: int = Field(30, ge=14, le=90)
    seed: int = Field(42, ge=0, le=2**31 - 1)
    start_date: date = date(2026, 7, 1)


class SegmentationRequest(BaseModel):
    k: int | None = Field(None, ge=2, le=12, description="Fix k, or leave empty for automatic selection")
    k_min: int = Field(4, ge=2, le=12)
    k_max: int = Field(8, ge=2, le=12)

    @field_validator("k_max")
    @classmethod
    def _range(cls, v, info):
        if v < info.data.get("k_min", 2):
            raise ValueError("k_max must be >= k_min")
        return v


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    objective: Objective = "peak_reduction"
    mechanism: Mechanism = "ptr"
    incentive_value: float | None = Field(None, ge=0, le=10, description="PTR rebate or CPP price (EUR/kWh)")
    target_segments: list[str] = Field(..., min_length=1)
    window_start_hour: int = Field(17, ge=0, le=23)
    window_end_hour: int = Field(21, ge=1, le=24)
    event_dates: list[date] = Field(..., min_length=1, max_length=10)
    max_customers: int = Field(40, ge=1, le=1000)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("name must contain at least 3 visible characters")
        return v


class TariffParams(BaseModel):
    flat: dict[str, float] | None = None
    tou: dict[str, float] | None = None
    cpp: dict[str, float] | None = None
    ptr: dict[str, float] | None = None
    rtp: dict[str, float] | None = None

    @field_validator("*")
    @classmethod
    def _non_negative(cls, v):
        if v is not None and any(x < 0 or x > 50 for x in v.values()):
            raise ValueError("tariff parameters must be between 0 and 50")
        return v


class TariffSimulationRequest(BaseModel):
    scope: Literal["customer", "segment", "portfolio"] = "customer"
    customer_id: str | None = None
    segment: str | None = None
    responsiveness: float = Field(0.5, ge=0, le=1, description="0 = no response, 1 = full response")
    reduction_share: float = Field(0.2, ge=0, le=1, description="Share of the response that is avoided (not shifted)")
    event_dates: list[date] | None = Field(None, max_length=10)
    window_start_hour: int = Field(17, ge=0, le=23)
    window_end_hour: int = Field(22, ge=1, le=24)
    params: TariffParams | None = None


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
