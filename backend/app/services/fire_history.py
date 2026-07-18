"""Fire-history matching: gives ongoing fires a stable identity across
satellite passes, so the public change log can show "N new fires" /
"N extinguished" events instead of re-listing every detection every fetch.

CORE PROBLEM SOLVED HERE: FIRMS detection ids are per-satellite-pass (sha1 of
lat/lon/acq_date/acq_time/satellite — see app.services.firms._hotspot_id), so
the SAME ongoing fire gets a NEW id on every pass. Identity across time is
established by GEOGRAPHIC PROXIMITY matching into the persistent firms_fires
table (app.models.FirmsFire), NOT by detection id.

TIME SEMANTICS (do not deviate — these fix real bugs):
  - first_seen_at / last_seen_at store the detection's SATELLITE ACQUISITION
    time (acquired_at), NEVER the fetch/wall-clock time. The FIRMS API window
    (24/48/72h) re-delivers old detections on every fetch; if last_seen_at
    were bumped to now() on every fetch, a dead fire would look "active"
    forever while its stale detection remains inside the window.
  - Extinguish rule: ANY active fire with last_seen_at < (now - grace_hours)
    becomes extinguished, unconditionally — this stays correct regardless of
    which hours window (24/48/72) triggered the fetch, and correctly
    extinguishes a fire whose only "touch" in this run was a re-delivered
    stale detection (its last_seen_at does not move to now()).
  - Idempotency: reprocessing the exact same detections (constant, due to
    overlapping windows) must not create duplicate fires or change
    last_seen_at — a re-seen detection matches its existing fire by
    proximity and max(acquired_at) is unchanged.

All datetimes handled here are NAIVE UTC (see app.models._utcnow — the rest
of the project stores naive UTC because SQLite drops tzinfo on round-trip).
Never compare naive vs aware datetimes.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
from typing import Protocol

from sqlalchemy.orm import Session

from app.models import FirmsFire

logger = logging.getLogger("zonda.fire_history")

_EARTH_RADIUS_KM = 6371.0


class _Detection(Protocol):
    """Structural shape this module needs from a detection. Matches the
    fields of app.schemas.FirmsHotspotOut, but kept as a Protocol so tests
    can pass lightweight stand-ins without importing that schema."""

    latitude: float
    longitude: float
    acquired_at: dt.datetime
    frp: float | None
    confidence: str


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points, in kilometers."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _to_naive_utc(value: dt.datetime) -> dt.datetime:
    """Normalize any datetime (naive-assumed-UTC or timezone-aware) to naive
    UTC, matching how the rest of the project stores timestamps."""
    if value.tzinfo is None:
        return value
    return value.astimezone(dt.timezone.utc).replace(tzinfo=None)


def _find_nearest_fire(
    latitude: float,
    longitude: float,
    candidate_fires: list[FirmsFire],
    radius_km: float,
) -> FirmsFire | None:
    nearest: FirmsFire | None = None
    nearest_distance = radius_km
    for fire in candidate_fires:
        distance = haversine_km(latitude, longitude, fire.last_latitude, fire.last_longitude)
        if distance <= nearest_distance:
            nearest = fire
            nearest_distance = distance
    return nearest


def process_detections(session: Session, detections: list) -> None:
    """Match detections into persistent fires by geographic proximity, then
    sweep stale active fires into "extinguished". Commits once at the end.

    See module docstring for the full algorithm and the bugs this design
    avoids. Safe to call repeatedly with overlapping/duplicate detections.
    """
    from app.config import get_settings

    settings = get_settings()
    radius_km = settings.firms_match_radius_km
    grace_hours = settings.firms_extinguished_grace_hours

    # Load ALL fires once (active + extinguished), not just active ones.
    # This same list gains newly-created fires as we go, so adjacent
    # detections from the SAME satellite pass merge into one fire instead of
    # creating N fires for N pixels of a single blaze.
    #
    # Extinguished fires MUST stay in the matching pool: FIRMS windows are up
    # to 5 days, so a detection whose fire already extinguished keeps being
    # redelivered for days after — without matching against extinguished
    # fires too, every such redelivery would spawn a duplicate fire at the
    # same coordinates, which violates the idempotency requirement. Matching
    # is harmless as long as we never let an old/equal-age redelivered
    # detection resurrect an extinguished fire's status or advance its
    # last_seen_at (see the acquired_at > last_seen_at guard below) — only a
    # genuinely NEWER detection (a real reignition) reactivates it.
    all_fires: list[FirmsFire] = session.query(FirmsFire).all()

    sorted_detections = sorted(detections, key=lambda d: _to_naive_utc(d.acquired_at))

    for detection in sorted_detections:
        latitude = detection.latitude
        longitude = detection.longitude
        acquired_at = _to_naive_utc(detection.acquired_at)

        matched = _find_nearest_fire(latitude, longitude, all_fires, radius_km)

        if matched is None:
            new_fire = FirmsFire(
                first_seen_at=acquired_at,
                last_seen_at=acquired_at,
                last_latitude=latitude,
                last_longitude=longitude,
                last_frp=detection.frp,
                last_confidence=detection.confidence,
                status="active",
            )
            session.add(new_fire)
            all_fires.append(new_fire)
            continue

        if acquired_at <= matched.last_seen_at:
            # Re-seen / out-of-order / redelivered-stale detection: this is
            # not new information (its acquisition time is no later than
            # what the fire already reflects). True no-op — do not touch
            # last_seen_at, position, or status. This is what keeps
            # reprocessing idempotent and lets an already-extinguished fire
            # STAY extinguished even though FIRMS keeps redelivering its old
            # detection for days.
            continue

        # Detection is strictly newer than the fire's last known state: a
        # genuine new sighting. Advance last_seen_at/position/frp/confidence.
        # If the fire had extinguished, this is a real reignition — bring it
        # back to active rather than silently spawning a duplicate row at
        # the same coordinates.
        matched.last_seen_at = acquired_at
        matched.last_latitude = latitude
        matched.last_longitude = longitude
        matched.last_frp = detection.frp
        matched.last_confidence = detection.confidence
        if matched.status == "extinguished":
            matched.status = "active"
            matched.extinguished_at = None

    # Extinguish sweep: unconditional on last_seen_at, regardless of whether
    # this fire was "touched" (matched) during this run — a fire touched only
    # by a stale re-delivered detection still has an old last_seen_at and
    # must extinguish just like one that got no detections at all.
    extinguished_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    cutoff = extinguished_at - dt.timedelta(hours=grace_hours)
    for fire in all_fires:
        if fire.status == "active" and fire.last_seen_at < cutoff:
            fire.status = "extinguished"
            fire.extinguished_at = extinguished_at

    session.commit()


def _normalize_acquired_at(detection):
    """app.schemas.FirmsHotspotOut carries acquired_at as an ISO 'Z' string
    (see app.services.firms._parse_row); process_detections works with real
    datetimes. Accept either so this entry point works with real hotspots
    from the FIRMS flow and with plain datetime-bearing detections in tests."""
    if isinstance(detection.acquired_at, str):
        parsed = dt.datetime.fromisoformat(detection.acquired_at.replace("Z", "+00:00"))
        detection = detection.model_copy(update={"acquired_at": parsed})
    return detection


def record_hotspots(hotspots: list) -> None:
    """Entry point called right after a successful fresh FIRMS fetch.

    Opens its own short-lived session so callers (app.services.firms) don't
    need to manage one, and NEVER raises — a bug here must not break the
    hotspots flow it hooks into. Exceptions are logged without their str()
    representation, since upstream-style exceptions can embed secrets (see
    the FIRMS MAP_KEY leak this project already hit in app.services.firms).
    """
    from app.database import get_session_factory

    session_factory = get_session_factory()
    session = session_factory()
    try:
        normalized = [_normalize_acquired_at(h) for h in hotspots]
        process_detections(session, normalized)
    except Exception as exc:  # noqa: BLE001 - must never break the hotspots flow
        logger.warning("fire_history: failed to record hotspots: %s", exc.__class__.__name__)
    finally:
        session.close()
