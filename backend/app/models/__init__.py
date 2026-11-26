"""ORM models (SQLAlchemy 2.0 declarative style)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _now() -> datetime:
    return datetime.now().replace(microsecond=0)


class Customer(Base):
    """A metered customer. Contains NO personal data (data minimisation):
    only a pseudonymous ID, a category and self-declared appliance flags."""

    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    category: Mapped[str] = mapped_column(String(16), index=True)
    contracted_power_kw: Mapped[float] = mapped_column(Float)
    has_ev: Mapped[bool] = mapped_column(Boolean, default=False)
    has_ac: Mapped[bool] = mapped_column(Boolean, default=False)
    has_washing_machine: Mapped[bool] = mapped_column(Boolean, default=False)
    has_dishwasher: Mapped[bool] = mapped_column(Boolean, default=False)
    has_electric_water_heater: Mapped[bool] = mapped_column(Boolean, default=False)
    has_flexible_process: Mapped[bool] = mapped_column(Boolean, default=False)
    has_in_home_display: Mapped[bool] = mapped_column(Boolean, default=False)
    preferred_channel: Mapped[str] = mapped_column(String(24), default="web_portal")
    consent_dr_programs: Mapped[bool] = mapped_column(Boolean, default=True)
    # Ground-truth archetype used by the synthetic generator. Only exposed by
    # the validation endpoint, never used by clustering or targeting.
    generator_profile: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Measurement(Base):
    """Hourly smart-meter reading (energy in kWh over the hour)."""

    __tablename__ = "measurements"
    __table_args__ = (Index("ix_meas_customer_ts", "customer_id", "timestamp", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    energy_kwh: Mapped[float] = mapped_column(Float)
    quality_flag: Mapped[str] = mapped_column(String(12), default="ok")  # ok | imputed


class WeatherObservation(Base):
    """Hourly outdoor temperature (synthetic in the demonstration)."""

    __tablename__ = "weather"

    timestamp: Mapped[datetime] = mapped_column(DateTime, primary_key=True)
    temperature_c: Mapped[float] = mapped_column(Float)


class DataQualityReport(Base):
    __tablename__ = "data_quality_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    source: Mapped[str] = mapped_column(String(32))  # generated | csv_import
    report: Mapped[dict] = mapped_column(JSON)


class SegmentationRun(Base):
    __tablename__ = "segmentation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    k: Mapped[int] = mapped_column(Integer)
    silhouette: Mapped[float] = mapped_column(Float)
    k_selection: Mapped[str] = mapped_column(String(16))  # auto | manual
    evaluation: Mapped[list] = mapped_column(JSON)  # metrics per candidate k
    profiles: Mapped[list] = mapped_column(JSON)  # segment profiles
    feature_names: Mapped[list] = mapped_column(JSON)
    validation: Mapped[dict] = mapped_column(JSON)
    assignments: Mapped[list["SegmentAssignment"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class SegmentAssignment(Base):
    __tablename__ = "segment_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("segmentation_runs.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    cluster_id: Mapped[int] = mapped_column(Integer)
    segment_label: Mapped[str] = mapped_column(String(64))
    distance_to_centroid: Mapped[float] = mapped_column(Float)
    run: Mapped[SegmentationRun] = relationship(back_populates="assignments")


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    objective: Mapped[str] = mapped_column(String(32))
    mechanism: Mapped[str] = mapped_column(String(32))
    incentive_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_segments: Mapped[list] = mapped_column(JSON)
    window_start_hour: Mapped[int] = mapped_column(Integer)
    window_end_hour: Mapped[int] = mapped_column(Integer)
    event_dates: Mapped[list] = mapped_column(JSON)
    max_customers: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|targeted|simulated
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    seed: Mapped[int] = mapped_column(Integer, default=0)
    results: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    targets: Mapped[list["CampaignTarget"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignTarget(Base):
    __tablename__ = "campaign_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    segment_label: Mapped[str] = mapped_column(String(64))
    priority_score: Mapped[float] = mapped_column(Float)
    expected_reduction_kw: Mapped[float] = mapped_column(Float)
    participation_probability: Mapped[float] = mapped_column(Float)
    channel: Mapped[str] = mapped_column(String(24))
    recommendations: Mapped[list] = mapped_column(JSON)
    participated: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    response_intensity: Mapped[float | None] = mapped_column(Float, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    campaign: Mapped[Campaign] = relationship(back_populates="targets")


class Notification(Base):
    """A targeted message. Always linked to a customer AND a campaign –
    the platform never broadcasts generic notifications."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
