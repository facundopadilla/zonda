"""Shared pytest fixtures: isolated tmp DB/uploads, generous rate limits, TestClient."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """Configure isolated env vars for a single test and reset cached singletons."""
    db_path = tmp_path / "zonda-test.db"
    uploads_dir = tmp_path / "uploads"

    monkeypatch.setenv("ZONDA_SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("ZONDA_ADMIN_USERNAME", "testadmin")
    monkeypatch.setenv("ZONDA_ADMIN_PASSWORD", "testpassword123")
    monkeypatch.setenv("ZONDA_DB_PATH", str(db_path))
    monkeypatch.setenv("ZONDA_UPLOADS_DIR", str(uploads_dir))
    monkeypatch.setenv("ZONDA_CORS_ORIGINS", "")
    # Generous defaults so functional tests aren't flaky; specific tests override.
    monkeypatch.setenv("ZONDA_RATE_LIMIT_CREATE_REPORT_PER_HOUR", "1000")
    monkeypatch.setenv("ZONDA_RATE_LIMIT_ACTIONS_PER_HOUR", "1000")
    monkeypatch.setenv("ZONDA_RATE_LIMIT_GEOCODE_PER_MINUTE", "1000")
    monkeypatch.setenv("ZONDA_RATE_LIMIT_ADMIN_LOGIN_PER_MINUTE", "1000")
    monkeypatch.setenv("ZONDA_RATE_LIMIT_GLOBAL_PER_MINUTE", "100000")
    monkeypatch.setenv("ZONDA_RATE_LIMIT_FIRMS_PER_MINUTE", "1000")
    monkeypatch.setenv("ZONDA_RATE_LIMIT_POIS_PER_MINUTE", "1000")
    # Disabled by default. A real backend/.env may set ZONDA_FIRMS_MAP_KEY for
    # local dev; pydantic-settings reads that file directly (env_file=".env"),
    # so monkeypatch.delenv on os.environ can't hide it — set it to an empty
    # string instead, which the settings' before-validator maps to None.
    monkeypatch.setenv("ZONDA_FIRMS_MAP_KEY", "")

    from app.config import get_settings

    get_settings.cache_clear()

    yield {"db_path": str(db_path), "uploads_dir": str(uploads_dir)}

    get_settings.cache_clear()


@pytest.fixture
def client(app_env):
    from app.database import reset_engine_cache
    from app.security import rate_limiter
    from app.services.firms import firms_cache
    from app.services.pois import pois_cache

    reset_engine_cache()
    rate_limiter.reset()
    firms_cache.reset()
    pois_cache.reset()

    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    reset_engine_cache()
    rate_limiter.reset()
    firms_cache.reset()
    pois_cache.reset()


@pytest.fixture
def admin_token(client):
    response = client.post(
        "/api/admin/login",
        json={"username": "testadmin", "password": "testpassword123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture
def auth_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


def make_report(client, x_forwarded_for: str | None = None, **overrides):
    """Helper: create a report with sane defaults, return the response.

    ``x_forwarded_for`` simulates a distinct client identity. It is sent as
    ``X-Real-IP``, matching the header the app actually trusts (the nginx-set
    header — see app.security.get_client_ip). The kwarg keeps its historical
    name so existing call sites don't need to change.
    """
    data = {
        "category": "incendio",
        "latitude": -24.7883,
        "longitude": -65.4106,
    }
    data.update(overrides)
    headers = {}
    if x_forwarded_for is not None:
        headers["X-Real-IP"] = x_forwarded_for
    return client.post("/api/reports", data=data, headers=headers)
