"""Pydantic request/response schemas matching the Zonda API contract exactly."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

Severity = Literal["low", "medium", "high", "critical"]
Status = Literal["pending", "verified", "resolved", "dismissed"]


def _as_utc_z(value: dt.datetime) -> str:
    """Serialize a datetime as ISO-8601 UTC ending in 'Z', per the API contract.

    SQLite drops tzinfo on round-trip, so values loaded from the DB come back
    naive even though they were stored as UTC (see app.models._utcnow). Treat
    naive datetimes as UTC rather than local time.
    """
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.timezone.utc)
    else:
        value = value.astimezone(dt.timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    icon: str
    color: str


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    description: str | None
    severity: Severity
    latitude: float
    longitude: float
    address: str | None
    photo_url: str | None
    status: Status
    confirmations: int
    resolved_votes: int
    created_at: dt.datetime
    updated_at: dt.datetime

    @field_serializer("created_at", "updated_at")
    def _serialize_timestamps(self, value: dt.datetime, _info) -> str:
        return _as_utc_z(value)


class ReportUpdate(BaseModel):
    """Admin partial update payload."""

    description: str | None = Field(default=None, max_length=500)
    severity: Severity | None = None
    status: Status | None = None
    category: str | None = None


class ConfirmOut(BaseModel):
    confirmations: int


class ResolveOut(BaseModel):
    resolved_votes: int
    status: Status


class StatsOut(BaseModel):
    total: int
    last_24h: int
    by_category: dict[str, int]
    by_status: dict[str, int]


class AdminLoginIn(BaseModel):
    username: str
    password: str


class AdminLoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class GeocodeResult(BaseModel):
    display_name: str
    lat: float
    lon: float


class ReverseGeocodeOut(BaseModel):
    address: str | None


class PushPublicKeyOut(BaseModel):
    key: str | None


class PushSubscriptionKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=200)


class PushSubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=500)
    keys: PushSubscriptionKeys

    @field_validator("endpoint")
    @classmethod
    def _endpoint_must_be_https_url(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("endpoint must be an https:// URL")
        return value


class PushSubscribeIn(BaseModel):
    subscription: PushSubscriptionIn
    lat: float
    lon: float
    radius_km: float = Field(default=5.0, gt=0, le=50)
    categories: list[str] = Field(default_factory=list)


class PushUnsubscribeIn(BaseModel):
    endpoint: str = Field(max_length=500)


class FirmsStatusOut(BaseModel):
    enabled: bool


Confidence = Literal["low", "nominal", "high"]
DayNight = Literal["D", "N"]


class FirmsHotspotOut(BaseModel):
    id: str
    latitude: float
    longitude: float
    frp: float | None
    brightness: float | None
    confidence: Confidence
    acquired_at: str
    satellite: str
    daynight: DayNight


class FirmsHotspotsOut(BaseModel):
    updated_at: str
    hotspots: list[FirmsHotspotOut]


PoiKind = Literal["bomberos", "policia", "veterinarias"]


class PoiOut(BaseModel):
    id: str
    kind: PoiKind
    name: str
    latitude: float
    longitude: float
    address: str | None
    phone: str | None


class PoisOut(BaseModel):
    updated_at: str
    pois: list[PoiOut]


FireHistoryEventKind = Literal["firms_new", "firms_extinguished", "citizen_new", "citizen_resolved"]


class FireHistoryFireOut(BaseModel):
    latitude: float
    longitude: float
    frp: float | None
    confidence: Confidence


class FireHistoryReportOut(BaseModel):
    id: int
    category: str
    severity: Severity
    address: str | None
    latitude: float
    longitude: float


class FireHistoryEventOut(BaseModel):
    occurred_at: dt.datetime
    kind: FireHistoryEventKind
    count: int | None = None
    fires: list[FireHistoryFireOut] | None = None
    report: FireHistoryReportOut | None = None

    @field_serializer("occurred_at")
    def _serialize_occurred_at(self, value: dt.datetime, _info) -> str:
        return _as_utc_z(value)


class FireHistoryOut(BaseModel):
    events: list[FireHistoryEventOut]
    next_before: str | None
