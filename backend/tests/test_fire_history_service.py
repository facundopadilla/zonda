"""Tests for the fire-history matching service: geographic identity across
satellite passes, idempotent reprocessing, and extinguish logic.

These operate directly on app.services.fire_history against a real (tmp) DB
session via the app_env fixture — no HTTP layer involved.
"""

from __future__ import annotations

import dataclasses
import datetime as dt

import pytest


# A point inside the Salta bbox (matches other test files' convention).
BASE_LAT = -24.7883
BASE_LON = -65.4106


@dataclasses.dataclass
class _Detection:
    """Minimal stand-in for a FirmsHotspotOut-shaped detection consumed by
    process_detections. Only the fields the service reads are needed."""

    latitude: float
    longitude: float
    acquired_at: dt.datetime
    frp: float | None = 12.5
    confidence: str = "nominal"


def _now_naive_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def _det(lat=BASE_LAT, lon=BASE_LON, minutes_ago=0, frp=12.5, confidence="nominal") -> _Detection:
    return _Detection(
        latitude=lat,
        longitude=lon,
        acquired_at=_now_naive_utc() - dt.timedelta(minutes=minutes_ago),
        frp=frp,
        confidence=confidence,
    )


@pytest.fixture
def db_session(app_env):
    """A real SQLAlchemy session against the isolated tmp DB, tables created."""
    from app.database import get_session_factory, init_db, reset_engine_cache

    reset_engine_cache()
    init_db()
    session_factory = get_session_factory()
    session = session_factory()
    yield session
    session.close()
    reset_engine_cache()


def _all_fires(session):
    from app.models import FirmsFire

    return session.query(FirmsFire).order_by(FirmsFire.id).all()


# --------------------------------------------------------------------------
# New fire creation
# --------------------------------------------------------------------------


def test_new_detection_creates_one_fire(db_session):
    from app.services.fire_history import process_detections

    detection = _det()
    process_detections(db_session, [detection])

    fires = _all_fires(db_session)
    assert len(fires) == 1
    fire = fires[0]
    assert fire.first_seen_at == detection.acquired_at
    assert fire.last_seen_at == detection.acquired_at
    assert fire.last_latitude == BASE_LAT
    assert fire.last_longitude == BASE_LON
    assert fire.status == "active"
    assert fire.extinguished_at is None


# --------------------------------------------------------------------------
# Proximity matching
# --------------------------------------------------------------------------


def test_detection_within_radius_matches_and_bumps_last_seen_to_max_acquired_at(db_session):
    from app.services.fire_history import process_detections

    older = _det(minutes_ago=60)
    # ~0.1 km offset in latitude — well within the default 1.0 km radius.
    newer = _det(lat=BASE_LAT + 0.0009, minutes_ago=0)

    process_detections(db_session, [older, newer])

    fires = _all_fires(db_session)
    assert len(fires) == 1
    fire = fires[0]
    assert fire.first_seen_at == older.acquired_at
    assert fire.last_seen_at == newer.acquired_at
    # last_latitude/longitude updated because newer.acquired_at >= previous last_seen_at
    assert fire.last_latitude == newer.latitude
    assert fire.last_longitude == newer.longitude


def test_out_of_order_older_detection_does_not_overwrite_newer_position(db_session):
    """If an older detection (by acquired_at) arrives after a newer one in the
    input list, last_seen_at must still reflect the max, and last_lat/lon must
    NOT regress to the older detection's position."""
    from app.services.fire_history import process_detections

    newer = _det(lat=BASE_LAT, minutes_ago=0)
    older = _det(lat=BASE_LAT + 0.0009, minutes_ago=60)

    # Pass out of chronological order — the service must sort internally.
    process_detections(db_session, [newer, older])

    fires = _all_fires(db_session)
    assert len(fires) == 1
    fire = fires[0]
    assert fire.last_seen_at == newer.acquired_at
    assert fire.last_latitude == newer.latitude
    assert fire.last_longitude == newer.longitude


def test_detection_beyond_radius_creates_second_fire(db_session):
    from app.services.fire_history import process_detections

    first = _det(lat=BASE_LAT, lon=BASE_LON)
    # ~11 km away in longitude at this latitude — well beyond the 1.0 km radius.
    far = _det(lat=BASE_LAT, lon=BASE_LON + 0.1)

    process_detections(db_session, [first, far])

    fires = _all_fires(db_session)
    assert len(fires) == 2


def test_same_pass_adjacent_detections_merge_into_one_fire(db_session):
    """Two detections from the same satellite pass (same acq timestamp),
    close together spatially, must merge into ONE fire — including matching
    against a fire created earlier in the SAME processing loop."""
    from app.services.fire_history import process_detections

    same_time = _now_naive_utc()
    pixel_a = _Detection(latitude=BASE_LAT, longitude=BASE_LON, acquired_at=same_time)
    pixel_b = _Detection(latitude=BASE_LAT + 0.0009, longitude=BASE_LON, acquired_at=same_time)
    pixel_c = _Detection(latitude=BASE_LAT + 0.0018, longitude=BASE_LON, acquired_at=same_time)

    process_detections(db_session, [pixel_a, pixel_b, pixel_c])

    fires = _all_fires(db_session)
    assert len(fires) == 1


# --------------------------------------------------------------------------
# Idempotency
# --------------------------------------------------------------------------


def test_reprocessing_identical_detections_is_idempotent(db_session):
    from app.services.fire_history import process_detections

    detection = _det()
    process_detections(db_session, [detection])
    fires_after_first = _all_fires(db_session)
    assert len(fires_after_first) == 1
    first_last_seen = fires_after_first[0].last_seen_at
    fire_id = fires_after_first[0].id

    # Re-process the EXACT same detection (simulates FIRMS window overlap).
    process_detections(db_session, [detection])

    fires_after_second = _all_fires(db_session)
    assert len(fires_after_second) == 1
    assert fires_after_second[0].id == fire_id
    assert fires_after_second[0].last_seen_at == first_last_seen


def test_reprocessing_identical_batch_does_not_duplicate_rows(db_session):
    from app.services.fire_history import process_detections

    same_time = _now_naive_utc()
    detections = [
        _Detection(latitude=BASE_LAT, longitude=BASE_LON, acquired_at=same_time),
        _Detection(latitude=BASE_LAT, longitude=BASE_LON + 0.1, acquired_at=same_time),
    ]
    process_detections(db_session, detections)
    assert len(_all_fires(db_session)) == 2

    process_detections(db_session, detections)
    assert len(_all_fires(db_session)) == 2


# --------------------------------------------------------------------------
# Extinguish logic
# --------------------------------------------------------------------------


def test_fire_with_old_last_seen_at_gets_extinguished_with_shared_timestamp(db_session):
    from app.models import FirmsFire
    from app.services.fire_history import process_detections

    old_time = _now_naive_utc() - dt.timedelta(hours=20)  # beyond default 12h grace
    fire1 = FirmsFire(
        first_seen_at=old_time,
        last_seen_at=old_time,
        last_latitude=BASE_LAT,
        last_longitude=BASE_LON,
        last_frp=10.0,
        last_confidence="nominal",
        status="active",
    )
    fire2 = FirmsFire(
        first_seen_at=old_time,
        last_seen_at=old_time,
        last_latitude=BASE_LAT,
        last_longitude=BASE_LON + 0.1,
        last_frp=10.0,
        last_confidence="nominal",
        status="active",
    )
    db_session.add_all([fire1, fire2])
    db_session.commit()

    # Process an unrelated fresh detection far away so both stale fires are
    # untouched by matching and should be swept as extinguished.
    fresh = _det(lat=BASE_LAT + 5.0, lon=BASE_LON + 5.0, minutes_ago=0)
    process_detections(db_session, [fresh])

    db_session.refresh(fire1)
    db_session.refresh(fire2)
    assert fire1.status == "extinguished"
    assert fire2.status == "extinguished"
    assert fire1.extinguished_at is not None
    assert fire1.extinguished_at == fire2.extinguished_at  # shared now() for the run


def test_fire_touched_by_old_redelivered_detection_still_gets_extinguished(db_session):
    """The core bug this design fixes: FIRMS' overlapping time windows (e.g.
    a 72h window) keep re-delivering the SAME old satellite pass on every
    fetch, long after the fire actually died. Reprocessing that pass must
    NOT bump last_seen_at to "now" (wall-clock/fetch time) just because we
    processed it again today — last_seen_at must stay pinned to the
    detection's real acquisition time, so the fire still extinguishes."""
    from app.services.fire_history import process_detections

    # The fire's one and only real detection was acquired 20h ago — already
    # beyond the default 12h grace window by the time we first process it.
    old_time = _now_naive_utc() - dt.timedelta(hours=20)
    stale_detection = _Detection(latitude=BASE_LAT, longitude=BASE_LON, acquired_at=old_time)

    # First fetch: creates the fire. Because its only detection is already
    # stale, it is correctly extinguished in this very run.
    process_detections(db_session, [stale_detection])
    fires = _all_fires(db_session)
    assert len(fires) == 1
    assert fires[0].last_seen_at == old_time
    assert fires[0].status == "extinguished"
    first_extinguished_at = fires[0].extinguished_at
    assert first_extinguished_at is not None

    # A LATER fetch (e.g. tomorrow) still has this same old pass inside its
    # 72h window and redelivers the identical detection. acquired_at is
    # unchanged (it's the same satellite pass) — reprocessing it must be a
    # no-op: last_seen_at stays at old_time, the fire stays extinguished,
    # and extinguished_at must not change either (idempotent).
    process_detections(db_session, [stale_detection])
    fires = _all_fires(db_session)
    assert len(fires) == 1
    assert fires[0].last_seen_at == old_time
    assert fires[0].status == "extinguished"
    assert fires[0].extinguished_at == first_extinguished_at


def test_recently_seen_fire_is_not_extinguished(db_session):
    from app.services.fire_history import process_detections

    detection = _det(minutes_ago=5)
    process_detections(db_session, [detection])

    fires = _all_fires(db_session)
    assert fires[0].status == "active"
    assert fires[0].extinguished_at is None


# --------------------------------------------------------------------------
# haversine_km
# --------------------------------------------------------------------------


def test_haversine_km_zero_distance_for_identical_points():
    from app.services.fire_history import haversine_km

    assert haversine_km(BASE_LAT, BASE_LON, BASE_LAT, BASE_LON) == pytest.approx(0.0, abs=1e-9)


def test_haversine_km_known_distance_roughly_correct():
    from app.services.fire_history import haversine_km

    # ~0.1 degree latitude difference is roughly 11.1 km.
    distance = haversine_km(BASE_LAT, BASE_LON, BASE_LAT + 0.1, BASE_LON)
    assert 10.5 < distance < 11.5


# --------------------------------------------------------------------------
# record_hotspots entry point
# --------------------------------------------------------------------------


def test_record_hotspots_swallows_exceptions_without_raising(app_env, monkeypatch):
    """record_hotspots must never propagate — a fire_history bug must not
    break the FIRMS hotspots flow it hooks into."""
    from app.database import init_db, reset_engine_cache
    from app.services import fire_history

    reset_engine_cache()
    init_db()

    def _boom(session, detections):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(fire_history, "process_detections", _boom)

    # Must not raise.
    fire_history.record_hotspots([_det()])


def test_record_hotspots_does_not_log_raw_exception_string(app_env, monkeypatch, caplog):
    """Known project incident: logging str(exc) from an upstream-style error
    can leak secrets embedded in exception messages (e.g. a URL containing an
    API key). record_hotspots must log exc.__class__.__name__, not str(exc)."""
    import logging

    from app.database import init_db, reset_engine_cache
    from app.services import fire_history

    reset_engine_cache()
    init_db()

    secret_marker = "SUPER-SECRET-MAP-KEY-12345"

    def _boom(session, detections):
        raise RuntimeError(f"failed calling https://example.com/{secret_marker}")

    monkeypatch.setattr(fire_history, "process_detections", _boom)

    with caplog.at_level(logging.WARNING, logger="zonda.fire_history"):
        fire_history.record_hotspots([_det()])

    full_log_text = "\n".join(record.getMessage() for record in caplog.records)
    assert secret_marker not in full_log_text
    assert "RuntimeError" in full_log_text


def test_record_hotspots_persists_via_short_lived_session(app_env):
    from app.database import init_db, reset_engine_cache
    from app.services import fire_history

    reset_engine_cache()
    init_db()

    fire_history.record_hotspots([_det()])

    # Verify persistence via a fresh session/factory, proving record_hotspots
    # committed and closed its own session rather than leaking an open one.
    from app.database import get_session_factory
    from app.models import FirmsFire

    session = get_session_factory()()
    try:
        count = session.query(FirmsFire).count()
    finally:
        session.close()
    assert count == 1
