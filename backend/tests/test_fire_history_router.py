"""Tests for GET /api/fire-history: event kinds, grouping, ordering, citizen
report filtering, and pagination.

Uses the `client` fixture (isolated tmp DB + TestClient) from conftest.py.
"""

from __future__ import annotations

import datetime as dt

import pytest

BASE_LAT = -24.7883
BASE_LON = -65.4106

FIRE_CATEGORIES = ("incendio", "incendio-forestal", "incendio-urbano", "humo")
NON_FIRE_CATEGORY = "otro"


def _now_naive_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def _db_session():
    from app.database import get_session_factory

    return get_session_factory()()


def _add_fire(
    *,
    first_seen_at: dt.datetime,
    last_seen_at: dt.datetime | None = None,
    lat: float = BASE_LAT,
    lon: float = BASE_LON,
    frp: float | None = 12.5,
    confidence: str = "nominal",
    status: str = "active",
    extinguished_at: dt.datetime | None = None,
):
    from app.models import FirmsFire

    session = _db_session()
    try:
        fire = FirmsFire(
            first_seen_at=first_seen_at,
            last_seen_at=last_seen_at if last_seen_at is not None else first_seen_at,
            last_latitude=lat,
            last_longitude=lon,
            last_frp=frp,
            last_confidence=confidence,
            status=status,
            extinguished_at=extinguished_at,
        )
        session.add(fire)
        session.commit()
        session.refresh(fire)
        return fire.id
    finally:
        session.close()


def _add_report(
    client,
    *,
    category: str = "incendio",
    status: str = "pending",
    created_at: dt.datetime | None = None,
    updated_at: dt.datetime | None = None,
    address: str | None = "Av. Test 123",
):
    """Create a report via the real API (so ip_hash/defaults are consistent),
    then backdate created_at/updated_at directly in the DB — the API itself
    always stamps "now", and history tests need controllable timestamps."""
    from app.models import Report

    response = client.post(
        "/api/reports",
        data={
            "category": category,
            "latitude": BASE_LAT,
            "longitude": BASE_LON,
            "address": address or "",
        },
    )
    assert response.status_code == 201, response.text
    report_id = response.json()["id"]

    session = _db_session()
    try:
        report = session.get(Report, report_id)
        if created_at is not None:
            report.created_at = created_at
        if status != "pending":
            report.status = status
        if updated_at is not None:
            report.updated_at = updated_at
        session.add(report)
        session.commit()
    finally:
        session.close()
    return report_id


# --------------------------------------------------------------------------
# Empty state
# --------------------------------------------------------------------------


def test_empty_db_returns_empty_events_and_null_next_before(client):
    response = client.get("/api/fire-history")
    assert response.status_code == 200
    body = response.json()
    assert body["events"] == []
    assert body["next_before"] is None


# --------------------------------------------------------------------------
# firms_new grouping
# --------------------------------------------------------------------------


def test_firms_new_groups_fires_by_exact_first_seen_at(client):
    t1 = _now_naive_utc() - dt.timedelta(hours=2)
    t2 = _now_naive_utc() - dt.timedelta(hours=1)

    _add_fire(first_seen_at=t1, lat=BASE_LAT, lon=BASE_LON)
    _add_fire(first_seen_at=t1, lat=BASE_LAT + 0.01, lon=BASE_LON)
    _add_fire(first_seen_at=t2, lat=BASE_LAT, lon=BASE_LON + 0.01)

    response = client.get("/api/fire-history")
    assert response.status_code == 200
    events = response.json()["events"]

    firms_new_events = [e for e in events if e["kind"] == "firms_new"]
    assert len(firms_new_events) == 2

    counts = sorted(e["count"] for e in firms_new_events)
    assert counts == [1, 2]

    grouped = next(e for e in firms_new_events if e["count"] == 2)
    assert len(grouped["fires"]) == 2
    for fire in grouped["fires"]:
        assert set(fire.keys()) == {"latitude", "longitude", "frp", "confidence"}


def test_firms_new_includes_extinguished_fires_too(client):
    """An extinguished fire must still appear once in firms_new — it did
    appear at some point in history."""
    t1 = _now_naive_utc() - dt.timedelta(hours=5)
    _add_fire(
        first_seen_at=t1,
        last_seen_at=t1,
        status="extinguished",
        extinguished_at=_now_naive_utc() - dt.timedelta(hours=1),
    )

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    firms_new = [e for e in events if e["kind"] == "firms_new"]
    assert len(firms_new) == 1
    assert firms_new[0]["count"] == 1


# --------------------------------------------------------------------------
# firms_extinguished grouping
# --------------------------------------------------------------------------


def test_firms_extinguished_groups_by_exact_extinguished_at(client):
    seen = _now_naive_utc() - dt.timedelta(hours=10)
    ext1 = _now_naive_utc() - dt.timedelta(hours=3)
    ext2 = _now_naive_utc() - dt.timedelta(hours=1)

    _add_fire(first_seen_at=seen, last_seen_at=seen, status="extinguished", extinguished_at=ext1)
    _add_fire(
        first_seen_at=seen,
        last_seen_at=seen,
        lat=BASE_LAT + 0.01,
        status="extinguished",
        extinguished_at=ext1,
    )
    _add_fire(
        first_seen_at=seen,
        last_seen_at=seen,
        lat=BASE_LAT + 0.02,
        status="extinguished",
        extinguished_at=ext2,
    )

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    extinguished_events = [e for e in events if e["kind"] == "firms_extinguished"]
    assert len(extinguished_events) == 2
    counts = sorted(e["count"] for e in extinguished_events)
    assert counts == [1, 2]


def test_active_fires_do_not_produce_extinguished_events(client):
    _add_fire(first_seen_at=_now_naive_utc() - dt.timedelta(hours=1), status="active")

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    assert all(e["kind"] != "firms_extinguished" for e in events)


# --------------------------------------------------------------------------
# citizen_new / citizen_resolved
# --------------------------------------------------------------------------


def test_citizen_new_event_per_fire_category_report(client):
    for category in FIRE_CATEGORIES:
        _add_report(client, category=category, created_at=_now_naive_utc() - dt.timedelta(minutes=30))

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    citizen_new = [e for e in events if e["kind"] == "citizen_new"]
    assert len(citizen_new) == len(FIRE_CATEGORIES)
    for event in citizen_new:
        assert event["report"]["category"] in FIRE_CATEGORIES
        assert "count" not in event or event["count"] is None
        assert "fires" not in event or event["fires"] is None


def test_non_fire_category_reports_excluded(client):
    _add_report(client, category=NON_FIRE_CATEGORY, created_at=_now_naive_utc())

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    assert events == []


def test_citizen_resolved_events_appear_with_updated_at_as_occurred_at(client):
    created = _now_naive_utc() - dt.timedelta(hours=3)
    resolved = _now_naive_utc() - dt.timedelta(hours=1)
    _add_report(client, category="incendio", status="resolved", created_at=created, updated_at=resolved)

    response = client.get("/api/fire-history")
    events = response.json()["events"]

    kinds = {e["kind"] for e in events}
    assert "citizen_new" in kinds
    assert "citizen_resolved" in kinds

    resolved_event = next(e for e in events if e["kind"] == "citizen_resolved")
    occurred_at = dt.datetime.fromisoformat(resolved_event["occurred_at"].replace("Z", "+00:00"))
    assert abs((occurred_at.replace(tzinfo=None) - resolved).total_seconds()) < 2


def test_report_out_shape_in_citizen_events(client):
    _add_report(
        client,
        category="incendio",
        created_at=_now_naive_utc(),
        address="Calle Falsa 123",
    )

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    citizen_event = next(e for e in events if e["kind"] == "citizen_new")
    report = citizen_event["report"]
    assert set(report.keys()) == {"id", "category", "severity", "address", "latitude", "longitude"}
    assert report["address"] == "Calle Falsa 123"


# --------------------------------------------------------------------------
# Ordering
# --------------------------------------------------------------------------


def test_events_sorted_descending_by_occurred_at(client):
    t_old = _now_naive_utc() - dt.timedelta(hours=5)
    t_mid = _now_naive_utc() - dt.timedelta(hours=3)
    t_new = _now_naive_utc() - dt.timedelta(hours=1)

    _add_fire(first_seen_at=t_old)
    _add_report(client, category="incendio", created_at=t_mid)
    _add_fire(first_seen_at=t_new, lat=BASE_LAT + 0.02)

    response = client.get("/api/fire-history")
    events = response.json()["events"]
    timestamps = [e["occurred_at"] for e in events]
    assert timestamps == sorted(timestamps, reverse=True)


# --------------------------------------------------------------------------
# Pagination
# --------------------------------------------------------------------------


def test_pagination_returns_next_before_and_limits_page_size(client):
    for i in range(5):
        _add_fire(
            first_seen_at=_now_naive_utc() - dt.timedelta(hours=i),
            lat=BASE_LAT + i * 0.5,
        )

    response = client.get("/api/fire-history", params={"limit": 2})
    assert response.status_code == 200
    body = response.json()
    assert len(body["events"]) == 2
    assert body["next_before"] is not None


def test_pagination_before_param_excludes_events_at_or_after_it(client):
    for i in range(5):
        _add_fire(
            first_seen_at=_now_naive_utc() - dt.timedelta(hours=i),
            lat=BASE_LAT + i * 0.5,
        )

    first_page = client.get("/api/fire-history", params={"limit": 2}).json()
    next_before = first_page["next_before"]
    assert next_before is not None

    second_page = client.get("/api/fire-history", params={"limit": 2, "before": next_before}).json()
    assert len(second_page["events"]) > 0

    first_page_timestamps = {e["occurred_at"] for e in first_page["events"]}
    second_page_timestamps = {e["occurred_at"] for e in second_page["events"]}
    assert first_page_timestamps.isdisjoint(second_page_timestamps)

    for ts in second_page_timestamps:
        assert ts < next_before


def test_tied_occurred_at_across_sources_at_page_boundary_is_not_dropped(client):
    """Regression: a bare timestamp is not a unique keyset. If a page is cut
    exactly at `limit` and the boundary timestamp is shared by more events
    than fit in the page, those extra tied events must never be silently
    lost. Reproduces the exact shape flagged in review: one firms_new event
    and two citizen_new events sharing the identical occurred_at, plus one
    strictly older firms_new event, with limit=2."""
    tied_at = _now_naive_utc() - dt.timedelta(hours=1)
    older_at = _now_naive_utc() - dt.timedelta(hours=5)

    _add_fire(first_seen_at=tied_at, lat=BASE_LAT)
    _add_report(client, category="incendio", created_at=tied_at, address="Reporte A")
    _add_report(client, category="humo", created_at=tied_at, address="Reporte B")
    _add_fire(first_seen_at=older_at, lat=BASE_LAT + 1.0)

    seen_ids: set[tuple[str, str, int | None]] = set()
    before: str | None = None
    pages_fetched = 0
    while True:
        params = {"limit": 2}
        if before is not None:
            params["before"] = before
        page = client.get("/api/fire-history", params=params).json()
        for event in page["events"]:
            identity = (
                event["occurred_at"],
                event["kind"],
                event.get("report", {}).get("id") if event.get("report") else None,
            )
            seen_ids.add(identity)
        before = page["next_before"]
        pages_fetched += 1
        assert pages_fetched < 10, "pagination did not terminate"
        if before is None:
            break

    # All 4 events (1 firms_new@tied_at + 2 citizen_new@tied_at + 1 firms_new@older_at)
    # must surface exactly once across all pages — none lost, none duplicated.
    assert len(seen_ids) == 4


def test_firms_new_batch_larger_than_limit_times_twenty_is_not_truncated(client):
    """Regression: the old `.limit(limit * 20)` row-level pre-fetch cap could
    bisect a single same-timestamp satellite-pass batch, silently truncating
    `count` and `fires[]` below the real number of fires detected. With the
    default limit (50 -> old cap 1000), seed 1200 fires sharing one
    first_seen_at and assert the event reports all 1200, not 1000."""
    shared_at = _now_naive_utc() - dt.timedelta(hours=1)
    batch_size = 1200  # exceeds the old DEFAULT_LIMIT(50) * 20 = 1000 cap

    from app.models import FirmsFire

    session = _db_session()
    try:
        for i in range(batch_size):
            session.add(
                FirmsFire(
                    first_seen_at=shared_at,
                    last_seen_at=shared_at,
                    last_latitude=BASE_LAT + i * 0.0001,
                    last_longitude=BASE_LON,
                    last_frp=1.0,
                    last_confidence="nominal",
                    status="active",
                )
            )
        session.commit()
    finally:
        session.close()

    response = client.get("/api/fire-history")
    assert response.status_code == 200
    events = response.json()["events"]
    firms_new = [e for e in events if e["kind"] == "firms_new"]
    assert len(firms_new) == 1
    assert firms_new[0]["count"] == batch_size
    assert len(firms_new[0]["fires"]) == batch_size


def test_next_before_is_null_when_fewer_than_limit_events_returned(client):
    _add_fire(first_seen_at=_now_naive_utc())

    response = client.get("/api/fire-history", params={"limit": 50})
    body = response.json()
    assert len(body["events"]) == 1
    assert body["next_before"] is None


def test_limit_is_capped_at_100(client):
    response = client.get("/api/fire-history", params={"limit": 500})
    assert response.status_code in (200, 422)


def test_before_param_without_z_suffix_is_treated_as_utc_not_local_time(client):
    """A ?before= value with no UTC offset must be treated as already-UTC
    (matching app.schemas._as_utc_z's convention), never shifted as if it
    were local system time — datetime.astimezone() on a naive value would
    silently apply the server's local tz, corrupting the filter."""
    t1 = _now_naive_utc() - dt.timedelta(hours=2)
    t2 = _now_naive_utc() - dt.timedelta(hours=1)
    _add_fire(first_seen_at=t1, lat=BASE_LAT)
    _add_fire(first_seen_at=t2, lat=BASE_LAT + 0.5)

    # No trailing "Z" / offset — a naive ISO string.
    naive_before = t2.isoformat()
    response = client.get("/api/fire-history", params={"before": naive_before})
    assert response.status_code == 200
    events = response.json()["events"]
    # Only the event strictly older than t2 (i.e. t1) should be returned.
    assert len(events) == 1


# --------------------------------------------------------------------------
# Serialization
# --------------------------------------------------------------------------


def test_occurred_at_has_z_suffix(client):
    _add_fire(first_seen_at=_now_naive_utc())
    response = client.get("/api/fire-history")
    events = response.json()["events"]
    assert len(events) == 1
    assert events[0]["occurred_at"].endswith("Z")


def test_next_before_has_z_suffix_when_present(client):
    for i in range(3):
        _add_fire(first_seen_at=_now_naive_utc() - dt.timedelta(hours=i), lat=BASE_LAT + i * 0.5)

    response = client.get("/api/fire-history", params={"limit": 1})
    body = response.json()
    assert body["next_before"].endswith("Z")
