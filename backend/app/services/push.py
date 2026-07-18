"""Web push notification matching and delivery.

notify_matching_subscriptions is intended to run as a BackgroundTask after a
report is created. It never raises: all failures are logged and swallowed so
push delivery issues can't break report creation.

It receives plain primitives (not the ORM Report instance) and opens its own
DB session. FastAPI runs BackgroundTasks *after* the response is sent, which
is after the request-scoped session from Depends(get_db) has already been
closed in get_db's `finally` block — sharing that session here would operate
on a closed connection and (since failures are swallowed) fail silently,
permanently breaking push delivery with no visible error.
"""

from __future__ import annotations

import json
import logging
import math

from pywebpush import WebPushException, webpush

from app.config import Settings
from app.database import get_session_factory
from app.models import PushSubscription

logger = logging.getLogger("zonda.push")

EARTH_RADIUS_KM = 6371.0
# Cap fan-out per report so a burst of reports during a real Zonda event can't
# serialize an unbounded number of blocking webpush calls in one background task.
MAX_NOTIFICATIONS_PER_REPORT = 200
# Degrees-of-latitude padding applied to the coarse SQL bounding-box prefilter,
# generous enough to never exclude a true match (max subscription radius is
# assumed well under ~200km ~= 1.8 degrees; padded further for longitude
# convergence at these latitudes).
_BBOX_PADDING_DEGREES = 3.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _category_matches(sub_categories: str, report_category: str) -> bool:
    if not sub_categories:
        return True  # empty list = all categories
    slugs = {slug.strip() for slug in sub_categories.split(",") if slug.strip()}
    return report_category in slugs


def notify_matching_subscriptions(
    report_id: int,
    report_category: str,
    report_latitude: float,
    report_longitude: float,
    report_address: str | None,
    report_description: str | None,
    category_name: str,
    settings: Settings,
) -> None:
    if not settings.vapid_public_key or not settings.vapid_private_key:
        return

    session_factory = get_session_factory()
    db = session_factory()
    try:
        try:
            # Coarse SQL bounding-box prefilter excludes most subscriptions
            # before any Python-side haversine math or network calls.
            subscriptions = (
                db.query(PushSubscription)
                .filter(
                    PushSubscription.latitude >= report_latitude - _BBOX_PADDING_DEGREES,
                    PushSubscription.latitude <= report_latitude + _BBOX_PADDING_DEGREES,
                    PushSubscription.longitude >= report_longitude - _BBOX_PADDING_DEGREES,
                    PushSubscription.longitude <= report_longitude + _BBOX_PADDING_DEGREES,
                )
                .limit(MAX_NOTIFICATIONS_PER_REPORT)
                .all()
            )
        except Exception:  # noqa: BLE001
            logger.exception("push: failed to load subscriptions")
            return

        body = report_address or (report_description or "")[:120] or f"{report_latitude:.4f}, {report_longitude:.4f}"
        payload = json.dumps(
            {
                "title": f"{category_name} cerca tuyo",
                "body": body,
                "url": f"/report/{report_id}",
            }
        )

        vapid_claims = {"sub": settings.vapid_claim_email}

        for sub in subscriptions:
            try:
                if not _category_matches(sub.categories, report_category):
                    continue
                distance = haversine_km(sub.latitude, sub.longitude, report_latitude, report_longitude)
                if distance > sub.radius_km:
                    continue

                webpush(
                    subscription_info={
                        "endpoint": sub.endpoint,
                        "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                    },
                    data=payload,
                    vapid_private_key=settings.vapid_private_key,
                    vapid_claims=dict(vapid_claims),
                )
            except WebPushException as exc:
                status_code = getattr(exc.response, "status_code", None)
                if status_code in (404, 410):
                    try:
                        db.delete(sub)
                        db.commit()
                    except Exception:  # noqa: BLE001
                        logger.exception("push: failed to delete stale subscription %s", sub.id)
                        db.rollback()
                else:
                    logger.warning("push: webpush failed for subscription %s: %s", sub.id, exc)
            except Exception:  # noqa: BLE001
                logger.exception("push: unexpected failure for subscription %s", sub.id)
    finally:
        db.close()
