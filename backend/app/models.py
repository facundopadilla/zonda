"""SQLAlchemy ORM models."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Category(Base):
    __tablename__ = "categories"

    slug: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    icon: Mapped[str] = mapped_column(String(10), nullable=False)
    color: Mapped[str] = mapped_column(String(7), nullable=False)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(50), ForeignKey("categories.slug"), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    severity: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    confirmations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resolved_votes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ip_hash: Mapped[str] = mapped_column(String(32), nullable=False)

    created_at: Mapped[dt.datetime] = mapped_column(default=_utcnow, nullable=False)
    updated_at: Mapped[dt.datetime] = mapped_column(default=_utcnow, onupdate=_utcnow, nullable=False)

    actions: Mapped[list["ReportAction"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_reports_created_at", "created_at"),
        Index("ix_reports_category", "category"),
        Index("ix_reports_status", "status"),
        Index("ix_reports_lat_lon", "latitude", "longitude"),
    )


class ReportAction(Base):
    """Tracks one confirm/resolve vote per ip_hash per report to enforce idempotency."""

    __tablename__ = "report_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=False)
    ip_hash: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)  # "confirm" | "resolve"

    report: Mapped["Report"] = relationship(back_populates="actions")

    __table_args__ = (
        UniqueConstraint("report_id", "ip_hash", "action", name="uq_report_ip_action"),
    )


class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)


class FirmsFire(Base):
    """A persistent fire, matched across satellite passes by geographic
    proximity (see app.services.fire_history). FIRMS detection ids are
    per-pass (sha1 of lat/lon/acq_date/acq_time/satellite), so the same
    ongoing fire gets a new id on every pass — this table is what gives it
    a stable identity over time for the fire-history feature."""

    __tablename__ = "firms_fires"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Satellite acquisition time of the first/most-recent matched detection —
    # NEVER the fetch/wall-clock time (see app.services.fire_history docstring).
    first_seen_at: Mapped[dt.datetime] = mapped_column(nullable=False)
    last_seen_at: Mapped[dt.datetime] = mapped_column(nullable=False)
    last_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    last_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    last_frp: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_confidence: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="active")  # "active" | "extinguished"
    extinguished_at: Mapped[dt.datetime | None] = mapped_column(nullable=True)

    __table_args__ = (
        Index("ix_firms_fires_first_seen_at", "first_seen_at"),
        Index("ix_firms_fires_last_seen_at", "last_seen_at"),
        Index("ix_firms_fires_status", "status"),
        Index("ix_firms_fires_extinguished_at", "extinguished_at"),
    )


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    endpoint: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(200), nullable=False)
    auth: Mapped[str] = mapped_column(String(200), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    radius_km: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    categories: Mapped[str] = mapped_column(String(500), nullable=False, default="")  # comma-separated slugs, "" = all
    # Owning client, for the per-client subscription cap in routers/push.py.
    ip_hash: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    created_at: Mapped[dt.datetime] = mapped_column(default=_utcnow, nullable=False)

    __table_args__ = (Index("ix_push_subscriptions_ip_hash", "ip_hash"),)
