"""Tests for the geocode rate-limit key fix (per-client, not a shared 'global' bucket)."""

from __future__ import annotations


def test_geocode_search_rate_limit_is_per_client(client, monkeypatch):
    from app.config import get_settings
    from app.security import rate_limiter

    monkeypatch.setenv("ZONDA_RATE_LIMIT_GEOCODE_PER_MINUTE", "1")
    get_settings.cache_clear()
    rate_limiter.reset()

    # Client A exhausts its budget...
    r1 = client.get("/api/geocode/search", params={"q": "Salta"}, headers={"X-Real-IP": "10.9.9.1"})
    r2 = client.get("/api/geocode/search", params={"q": "Salta"}, headers={"X-Real-IP": "10.9.9.1"})
    assert r1.status_code in (200, 502)  # network call may fail in sandboxed test envs
    assert r2.status_code == 429

    # ...but client B is unaffected (was previously a shared "global" bucket).
    r3 = client.get("/api/geocode/search", params={"q": "Salta"}, headers={"X-Real-IP": "10.9.9.2"})
    assert r3.status_code != 429

    get_settings.cache_clear()
    rate_limiter.reset()


def test_geocode_reverse_rate_limit_is_per_client(client, monkeypatch):
    from app.config import get_settings
    from app.security import rate_limiter

    monkeypatch.setenv("ZONDA_RATE_LIMIT_GEOCODE_PER_MINUTE", "1")
    get_settings.cache_clear()
    rate_limiter.reset()

    params = {"lat": -24.7883, "lon": -65.4106}
    r1 = client.get("/api/geocode/reverse", params=params, headers={"X-Real-IP": "10.9.9.3"})
    r2 = client.get("/api/geocode/reverse", params=params, headers={"X-Real-IP": "10.9.9.3"})
    assert r1.status_code in (200, 502)
    assert r2.status_code == 429

    r3 = client.get("/api/geocode/reverse", params=params, headers={"X-Real-IP": "10.9.9.4"})
    assert r3.status_code != 429

    get_settings.cache_clear()
    rate_limiter.reset()
