"""Tests for confirm/resolve votes, anti-spam proximity check, and rate limiting."""

from __future__ import annotations

import os

from tests.conftest import make_report


def test_confirm_increments_once_per_ip(client):
    report = make_report(client).json()
    report_id = report["id"]

    response = client.post(f"/api/reports/{report_id}/confirm")
    assert response.status_code == 200
    assert response.json()["confirmations"] == 1

    # Same IP again: idempotent, no increment.
    response = client.post(f"/api/reports/{report_id}/confirm")
    assert response.status_code == 200
    assert response.json()["confirmations"] == 1

    # Different IP: increments.
    response = client.post(
        f"/api/reports/{report_id}/confirm", headers={"X-Real-IP": "10.1.1.1"}
    )
    assert response.json()["confirmations"] == 2


def test_resolve_auto_status_at_three_votes(client):
    report = make_report(client).json()
    report_id = report["id"]

    ips = ["10.2.2.1", "10.2.2.2", "10.2.2.3"]
    last_response = None
    for ip in ips:
        last_response = client.post(
            f"/api/reports/{report_id}/resolve", headers={"X-Real-IP": ip}
        )
        assert last_response.status_code == 200

    body = last_response.json()
    assert body["resolved_votes"] == 3
    assert body["status"] == "resolved"

    fetched = client.get(f"/api/reports/{report_id}").json()
    assert fetched["status"] == "resolved"


def test_resolve_idempotent_per_ip(client):
    report = make_report(client).json()
    report_id = report["id"]

    client.post(f"/api/reports/{report_id}/resolve", headers={"X-Real-IP": "10.3.3.1"})
    response = client.post(f"/api/reports/{report_id}/resolve", headers={"X-Real-IP": "10.3.3.1"})
    assert response.json()["resolved_votes"] == 1


def test_confirm_not_found(client):
    response = client.post("/api/reports/999999/confirm")
    assert response.status_code == 404


def test_anti_spam_409_same_ip_category_proximity(client):
    first = make_report(
        client, category="incendio", latitude=-24.7883, longitude=-65.4106, x_forwarded_for="10.4.4.1"
    )
    assert first.status_code == 201

    # ~50m away, same category, same IP, within 10 minutes -> 409
    second = make_report(
        client, category="incendio", latitude=-24.7887, longitude=-65.4106, x_forwarded_for="10.4.4.1"
    )
    assert second.status_code == 409


def test_anti_spam_allows_different_category(client):
    make_report(
        client, category="incendio", latitude=-24.7883, longitude=-65.4106, x_forwarded_for="10.4.4.2"
    )
    response = make_report(
        client, category="humo", latitude=-24.7883, longitude=-65.4106, x_forwarded_for="10.4.4.2"
    )
    assert response.status_code == 201


def test_anti_spam_allows_far_away_location(client):
    make_report(
        client, category="incendio", latitude=-24.7883, longitude=-65.4106, x_forwarded_for="10.4.4.3"
    )
    # Roughly 1km+ away.
    response = make_report(
        client, category="incendio", latitude=-24.7983, longitude=-65.4106, x_forwarded_for="10.4.4.3"
    )
    assert response.status_code == 201


def test_anti_spam_allows_different_ip(client):
    make_report(
        client, category="incendio", latitude=-24.7883, longitude=-65.4106, x_forwarded_for="10.4.4.4"
    )
    response = make_report(
        client, category="incendio", latitude=-24.7883, longitude=-65.4106, x_forwarded_for="10.4.4.5"
    )
    assert response.status_code == 201


def test_create_report_rate_limited(client, monkeypatch):
    from app.config import get_settings
    from app.security import rate_limiter

    monkeypatch.setenv("ZONDA_RATE_LIMIT_CREATE_REPORT_PER_HOUR", "2")
    get_settings.cache_clear()
    rate_limiter.reset()

    ip = "10.5.5.1"
    r1 = make_report(client, category="incendio", x_forwarded_for=ip)
    r2 = make_report(client, category="humo", x_forwarded_for=ip)
    r3 = make_report(client, category="poste-caido", x_forwarded_for=ip)

    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers

    get_settings.cache_clear()
