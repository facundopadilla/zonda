"""Public fire-history change log: merges FIRMS fire lifecycle events (new /
extinguished, grouped by satellite pass) with fire-related citizen report
events (new / resolved) into one chronological, paginated feed.

See app.services.fire_history for how FIRMS detections are matched into
persistent fires across satellite passes (the identity problem this whole
feature exists to solve).
"""

from __future__ import annotations

import datetime as dt
import itertools

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import FirmsFire, Report
from app.schemas import (
    FireHistoryEventOut,
    FireHistoryFireOut,
    FireHistoryOut,
    FireHistoryReportOut,
)
from app.security import enforce_rate_limit, get_client_ip

router = APIRouter(prefix="/fire-history", tags=["fire-history"])

# Fire-related citizen report categories (see app.seed for the full category list).
FIRE_REPORT_CATEGORIES = ("incendio", "incendio-forestal", "incendio-urbano", "humo")

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


def _to_naive_utc(value: dt.datetime) -> dt.datetime:
    """Normalize an incoming ?before= datetime to naive UTC for comparison
    against DB columns, which are stored naive UTC (SQLite drops tzinfo on
    round-trip — see app.models._utcnow). A naive input (no offset) is
    treated as already-UTC, matching app.schemas._as_utc_z's convention —
    NOT local system time, which datetime.astimezone() would assume."""
    if value.tzinfo is None:
        return value
    return value.astimezone(dt.timezone.utc).replace(tzinfo=None)


def _firms_event_out(kind: str, occurred_at: dt.datetime, group_fires: list[FirmsFire]) -> FireHistoryEventOut:
    return FireHistoryEventOut(
        occurred_at=occurred_at,
        kind=kind,
        count=len(group_fires),
        fires=[
            FireHistoryFireOut(
                latitude=f.last_latitude,
                longitude=f.last_longitude,
                frp=f.last_frp,
                confidence=f.last_confidence,
            )
            for f in group_fires
        ],
    )


def _fetch_firms_new_events(db: Session, before: dt.datetime | None, limit: int) -> list[FireHistoryEventOut]:
    """One event per distinct first_seen_at, across ALL statuses — an
    extinguished fire still appeared once and belongs in the history.

    Pages at the TIMESTAMP grain (distinct first_seen_at values), not the
    fire-row grain: first select up to `limit` distinct timestamps, then
    fetch every fire for exactly those timestamps. This guarantees a
    same-timestamp batch (e.g. hundreds of fires from one satellite pass)
    is never bisected by a row-level cap — count/fires always reflect the
    full batch, however large.
    """
    ts_query = db.query(FirmsFire.first_seen_at).distinct()
    if before is not None:
        ts_query = ts_query.filter(FirmsFire.first_seen_at < before)
    timestamps = [
        row[0] for row in ts_query.order_by(FirmsFire.first_seen_at.desc()).limit(limit).all()
    ]
    if not timestamps:
        return []

    fires = (
        db.query(FirmsFire)
        .filter(FirmsFire.first_seen_at.in_(timestamps))
        .order_by(FirmsFire.first_seen_at.desc())
        .all()
    )

    events: list[FireHistoryEventOut] = []
    fires_sorted = sorted(fires, key=lambda f: f.first_seen_at, reverse=True)
    for occurred_at, group in itertools.groupby(fires_sorted, key=lambda f: f.first_seen_at):
        events.append(_firms_event_out("firms_new", occurred_at, list(group)))
    events.sort(key=lambda e: e.occurred_at, reverse=True)
    return events


def _fetch_firms_extinguished_events(
    db: Session, before: dt.datetime | None, limit: int
) -> list[FireHistoryEventOut]:
    """One event per distinct extinguished_at, extinguished fires only.

    Same timestamp-grain pagination as _fetch_firms_new_events, for the
    same reason: a same-run extinguish batch must never be truncated by a
    row-level cap.
    """
    ts_query = (
        db.query(FirmsFire.extinguished_at)
        .filter(FirmsFire.status == "extinguished", FirmsFire.extinguished_at.isnot(None))
        .distinct()
    )
    if before is not None:
        ts_query = ts_query.filter(FirmsFire.extinguished_at < before)
    timestamps = [
        row[0] for row in ts_query.order_by(FirmsFire.extinguished_at.desc()).limit(limit).all()
    ]
    if not timestamps:
        return []

    fires = (
        db.query(FirmsFire)
        .filter(FirmsFire.status == "extinguished", FirmsFire.extinguished_at.in_(timestamps))
        .order_by(FirmsFire.extinguished_at.desc())
        .all()
    )

    events: list[FireHistoryEventOut] = []
    fires_sorted = sorted(fires, key=lambda f: f.extinguished_at, reverse=True)
    for occurred_at, group in itertools.groupby(fires_sorted, key=lambda f: f.extinguished_at):
        events.append(_firms_event_out("firms_extinguished", occurred_at, list(group)))
    events.sort(key=lambda e: e.occurred_at, reverse=True)
    return events


def _report_out(report: Report) -> FireHistoryReportOut:
    return FireHistoryReportOut(
        id=report.id,
        category=report.category,
        severity=report.severity,
        address=report.address,
        latitude=report.latitude,
        longitude=report.longitude,
    )


def _fetch_citizen_new_events(db: Session, before: dt.datetime | None, limit: int) -> list[FireHistoryEventOut]:
    query = db.query(Report).filter(Report.category.in_(FIRE_REPORT_CATEGORIES))
    if before is not None:
        query = query.filter(Report.created_at < before)
    reports = query.order_by(Report.created_at.desc()).limit(limit).all()
    return [
        FireHistoryEventOut(occurred_at=report.created_at, kind="citizen_new", report=_report_out(report))
        for report in reports
    ]


def _fetch_citizen_resolved_events(db: Session, before: dt.datetime | None, limit: int) -> list[FireHistoryEventOut]:
    # updated_at is a proxy for "resolved at": it is the only resolution
    # timestamp the Report model has, but it also bumps on confirm/resolve
    # vote actions (see app.routers.reports) even before the resolved-votes
    # threshold flips status to "resolved". Acceptable for this feature —
    # no schema change — since we only reach this event for status ==
    # "resolved" reports, where updated_at reflects at least that flip.
    query = db.query(Report).filter(Report.category.in_(FIRE_REPORT_CATEGORIES), Report.status == "resolved")
    if before is not None:
        query = query.filter(Report.updated_at < before)
    reports = query.order_by(Report.updated_at.desc()).limit(limit).all()
    return [
        FireHistoryEventOut(occurred_at=report.updated_at, kind="citizen_resolved", report=_report_out(report))
        for report in reports
    ]


@router.get("", response_model=FireHistoryOut)
def fire_history(
    request: Request,
    before: dt.datetime | None = Query(default=None),
    limit: int = Query(default=DEFAULT_LIMIT),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> FireHistoryOut:
    enforce_rate_limit("fire_history", get_client_ip(request), settings.rate_limit_firms_per_minute, window_seconds=60)

    limit = max(1, min(limit, MAX_LIMIT))
    before_naive = _to_naive_utc(before) if before is not None else None

    merged: list[FireHistoryEventOut] = []
    merged.extend(_fetch_firms_new_events(db, before_naive, limit))
    merged.extend(_fetch_firms_extinguished_events(db, before_naive, limit))
    merged.extend(_fetch_citizen_new_events(db, before_naive, limit))
    merged.extend(_fetch_citizen_resolved_events(db, before_naive, limit))

    merged.sort(key=lambda e: e.occurred_at, reverse=True)

    # A bare timestamp is not a unique keyset: if we cut the page exactly at
    # `limit` and multiple events (possibly from different sources) share
    # the occurred_at of the last included item, some of those tied events
    # could be excluded from this page yet also excluded from the next page
    # (which filters strictly "< next_before"), permanently dropping them.
    # Extend the page to include every event tied with the boundary item, so
    # next_before (the page's min occurred_at) is always strictly older than
    # everything still on the page — a page boundary never falls inside a
    # tie. Ties are rare (see per-source grouping/precision) and bounded by
    # each source's own `limit` cap, so this cannot grow unbounded.
    full_page = len(merged) >= limit
    if full_page and len(merged) > limit:
        boundary_at = merged[limit - 1].occurred_at
        cutoff = limit
        while cutoff < len(merged) and merged[cutoff].occurred_at == boundary_at:
            cutoff += 1
        page = merged[:cutoff]
    else:
        page = merged[:limit]

    next_before: str | None = None
    if full_page:
        oldest = min(e.occurred_at for e in page)
        oldest_utc = oldest.replace(tzinfo=dt.timezone.utc) if oldest.tzinfo is None else oldest
        next_before = oldest_utc.isoformat().replace("+00:00", "Z")

    return FireHistoryOut(events=page, next_before=next_before)
