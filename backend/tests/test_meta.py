"""Tests for /api/health, /api/categories, /api/stats."""

from __future__ import annotations

from tests.conftest import make_report


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_categories_seeded(client):
    response = client.get("/api/categories")
    assert response.status_code == 200
    categories = response.json()
    assert len(categories) == 14
    slugs = {c["slug"] for c in categories}
    assert "incendio" in slugs
    assert "otro" in slugs
    for cat in categories:
        assert set(cat.keys()) == {"slug", "name", "icon", "color"}


def test_stats_empty(client):
    response = client.get("/api/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 0
    assert body["last_24h"] == 0
    assert body["by_category"] == {}
    assert body["by_status"] == {}


def test_stats_counts_reports(client):
    make_report(client, category="incendio", x_forwarded_for="10.0.0.1")
    make_report(client, category="humo", x_forwarded_for="10.0.0.2")
    make_report(client, category="incendio", x_forwarded_for="10.0.0.3")

    response = client.get("/api/stats")
    body = response.json()
    assert body["total"] == 3
    assert body["last_24h"] == 3
    assert body["by_category"]["incendio"] == 2
    assert body["by_category"]["humo"] == 1
    assert body["by_status"]["pending"] == 3
