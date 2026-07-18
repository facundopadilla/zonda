"""Tests for app.services.push.notify_matching_subscriptions.

Regression coverage for the critical bug where the function was called with
the request-scoped SQLAlchemy session, which FastAPI's BackgroundTasks run
*after* that session has already been closed by get_db's `finally` block.
The fix has the function open its own session and take primitives instead of
the ORM Report instance.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest


@pytest.fixture
def push_settings(app_env, monkeypatch):
    monkeypatch.setenv("ZONDA_VAPID_PUBLIC_KEY", "fake-public-key")
    monkeypatch.setenv("ZONDA_VAPID_PRIVATE_KEY", "fake-private-key")

    from app.config import get_settings
    from app.database import reset_engine_cache

    get_settings.cache_clear()
    reset_engine_cache()  # app_env points ZONDA_DB_PATH at a fresh tmp_path per test
    settings = get_settings()
    yield settings
    get_settings.cache_clear()
    reset_engine_cache()


def _add_subscription(db, *, endpoint, lat, lon, radius_km=5.0, categories="", ip_hash="test"):
    from app.models import PushSubscription

    sub = PushSubscription(
        endpoint=endpoint,
        p256dh="p256dh",
        auth="auth",
        latitude=lat,
        longitude=lon,
        radius_km=radius_km,
        categories=categories,
        ip_hash=ip_hash,
    )
    db.add(sub)
    db.commit()
    return sub


def test_notify_works_after_request_session_is_closed(push_settings):
    """The core regression test: simulate the exact FastAPI BackgroundTask
    ordering by closing the "request" session before calling the function,
    exactly like get_db's finally-close does before background tasks run."""
    from app.database import get_db, init_db
    from app.services.push import notify_matching_subscriptions

    init_db()
    request_db = next(get_db())
    _add_subscription(request_db, endpoint="https://push.example.com/near", lat=-24.7883, lon=-65.4106)
    request_db.close()  # simulate get_db's finally, which runs before BackgroundTasks

    with patch("app.services.push.webpush") as mock_webpush:
        notify_matching_subscriptions(
            report_id=1,
            report_category="incendio",
            report_latitude=-24.7883,
            report_longitude=-65.4106,
            report_address="Av. Test 123",
            report_description=None,
            category_name="Incendio",
            settings=push_settings,
        )

    assert mock_webpush.call_count == 1


def test_notify_filters_by_radius_and_category(push_settings):
    from app.database import get_db, init_db
    from app.services.push import notify_matching_subscriptions

    init_db()
    db = next(get_db())
    # Matches: within radius, matching category.
    _add_subscription(
        db, endpoint="https://push.example.com/match", lat=-24.7883, lon=-65.4106, categories="incendio"
    )
    # Too far: same category, but offset far enough to exceed a tiny radius_km.
    _add_subscription(
        db, endpoint="https://push.example.com/far", lat=-24.9, lon=-65.4106, radius_km=0.01
    )
    # Wrong category: within radius but doesn't subscribe to this category.
    _add_subscription(
        db, endpoint="https://push.example.com/wrong-category", lat=-24.7883, lon=-65.4106, categories="humo"
    )
    db.close()

    with patch("app.services.push.webpush") as mock_webpush:
        notify_matching_subscriptions(
            report_id=2,
            report_category="incendio",
            report_latitude=-24.7883,
            report_longitude=-65.4106,
            report_address=None,
            report_description="fuego",
            category_name="Incendio",
            settings=push_settings,
        )

    assert mock_webpush.call_count == 1
    called_endpoint = mock_webpush.call_args.kwargs["subscription_info"]["endpoint"]
    assert called_endpoint == "https://push.example.com/match"


def test_notify_noop_when_vapid_not_configured(app_env):
    from app.config import get_settings
    from app.services.push import notify_matching_subscriptions

    get_settings.cache_clear()
    settings = get_settings()
    assert settings.vapid_public_key is None

    with patch("app.services.push.webpush") as mock_webpush:
        notify_matching_subscriptions(
            report_id=3,
            report_category="incendio",
            report_latitude=-24.7883,
            report_longitude=-65.4106,
            report_address=None,
            report_description=None,
            category_name="Incendio",
            settings=settings,
        )

    mock_webpush.assert_not_called()
