"""Tests for /api/push/subscribe: 503 when unconfigured, validation, per-client cap."""

from __future__ import annotations

import pytest


def _subscription(endpoint: str) -> dict:
    return {
        "subscription": {
            "endpoint": endpoint,
            "keys": {"p256dh": "fake-p256dh-key", "auth": "fake-auth-key"},
        },
        "lat": -24.7883,
        "lon": -65.4106,
        "radius_km": 5.0,
        "categories": [],
    }


@pytest.fixture
def vapid_configured(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("ZONDA_VAPID_PUBLIC_KEY", "fake-public-key")
    monkeypatch.setenv("ZONDA_VAPID_PRIVATE_KEY", "fake-private-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_subscribe_503_when_vapid_not_configured(client):
    response = client.post("/api/push/subscribe", json=_subscription("https://push.example.com/a"))
    assert response.status_code == 503


def test_subscribe_rejects_non_https_endpoint(client, vapid_configured):
    payload = _subscription("http://push.example.com/a")
    response = client.post("/api/push/subscribe", json=payload)
    assert response.status_code == 422


def test_subscribe_creates_and_updates(client, vapid_configured):
    payload = _subscription("https://push.example.com/unique-1")
    response = client.post("/api/push/subscribe", json=payload)
    assert response.status_code == 201

    # Same endpoint again: updates in place, does not error or duplicate.
    response = client.post("/api/push/subscribe", json=payload)
    assert response.status_code == 201


def test_subscribe_enforces_per_client_cap(client, vapid_configured, monkeypatch):
    from app.routers import push as push_router

    monkeypatch.setattr(push_router, "MAX_SUBSCRIPTIONS_PER_CLIENT", 2)

    for i in range(2):
        payload = _subscription(f"https://push.example.com/cap-{i}")
        response = client.post("/api/push/subscribe", json=payload, headers={"X-Real-IP": "10.5.5.1"})
        assert response.status_code == 201

    # Third distinct endpoint from the same client exceeds the cap.
    payload = _subscription("https://push.example.com/cap-overflow")
    response = client.post("/api/push/subscribe", json=payload, headers={"X-Real-IP": "10.5.5.1"})
    assert response.status_code == 429

    # A different client is unaffected.
    payload = _subscription("https://push.example.com/cap-other-client")
    response = client.post("/api/push/subscribe", json=payload, headers={"X-Real-IP": "10.5.5.2"})
    assert response.status_code == 201


def test_unsubscribe_is_idempotent(client, vapid_configured):
    payload = _subscription("https://push.example.com/unsub-1")
    client.post("/api/push/subscribe", json=payload)

    response = client.request(
        "DELETE", "/api/push/subscribe", json={"endpoint": "https://push.example.com/unsub-1"}
    )
    assert response.status_code == 204

    # Deleting again (already gone) is still a no-op success, not an error.
    response = client.request(
        "DELETE", "/api/push/subscribe", json={"endpoint": "https://push.example.com/unsub-1"}
    )
    assert response.status_code == 204
