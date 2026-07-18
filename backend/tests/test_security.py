"""Unit tests for security primitives: password hashing, JWT, ip_hash, rate limiter."""

from __future__ import annotations

import time

import jwt as pyjwt
import pytest

from unittest.mock import MagicMock

from app.config import Settings
from app.security import (
    RateLimiter,
    compute_ip_hash,
    create_access_token,
    decode_access_token,
    get_client_ip,
    hash_password,
    verify_password,
)


def _make_request(headers: dict[str, str], client_host: str | None = "127.0.0.1"):
    request = MagicMock()
    request.headers = headers
    request.client = MagicMock(host=client_host) if client_host else None
    return request


def test_password_hash_and_verify_roundtrip():
    hashed = hash_password("s3cret!")
    assert hashed != "s3cret!"
    assert verify_password("s3cret!", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_create_and_decode():
    settings = Settings(secret_key="unit-test-secret")
    token = create_access_token("admin", settings)
    payload = decode_access_token(token, settings)
    assert payload["sub"] == "admin"


def test_jwt_decode_fails_with_wrong_secret():
    settings = Settings(secret_key="secret-a")
    other_settings = Settings(secret_key="secret-b")
    token = create_access_token("admin", settings)
    with pytest.raises(pyjwt.PyJWTError):
        decode_access_token(token, other_settings)


def test_ip_hash_is_deterministic_and_scoped_to_secret():
    settings_a = Settings(secret_key="secret-a")
    settings_b = Settings(secret_key="secret-b")

    hash_a1 = compute_ip_hash("1.2.3.4", settings_a)
    hash_a2 = compute_ip_hash("1.2.3.4", settings_a)
    hash_b = compute_ip_hash("1.2.3.4", settings_b)

    assert hash_a1 == hash_a2
    assert hash_a1 != hash_b
    assert len(hash_a1) == 32


def test_rate_limiter_allows_up_to_limit_then_blocks():
    limiter = RateLimiter()
    for _ in range(3):
        assert limiter.check("bucket", "key", limit=3, window_seconds=60) is None
    retry_after = limiter.check("bucket", "key", limit=3, window_seconds=60)
    assert retry_after is not None
    assert retry_after > 0


def test_rate_limiter_scopes_by_key():
    limiter = RateLimiter()
    assert limiter.check("bucket", "key-a", limit=1, window_seconds=60) is None
    assert limiter.check("bucket", "key-a", limit=1, window_seconds=60) is not None
    # A different key is not affected by key-a's usage.
    assert limiter.check("bucket", "key-b", limit=1, window_seconds=60) is None


def test_rate_limiter_window_expires():
    limiter = RateLimiter()
    assert limiter.check("bucket", "key", limit=1, window_seconds=0.05) is None
    assert limiter.check("bucket", "key", limit=1, window_seconds=0.05) is not None
    time.sleep(0.06)
    assert limiter.check("bucket", "key", limit=1, window_seconds=0.05) is None


def test_rate_limiter_sweep_removes_expired_keys():
    limiter = RateLimiter()
    limiter.check("bucket", "key-a", limit=1, window_seconds=0.05)
    assert ("bucket", "key-a") in limiter._hits
    time.sleep(0.06)
    limiter._sweep_expired(window_seconds=0.05)
    assert ("bucket", "key-a") not in limiter._hits


def test_get_client_ip_trusts_x_real_ip_over_spoofed_forwarded_for():
    """nginx sets X-Real-IP = $remote_addr (trusted). X-Forwarded-For is
    client-appendable (nginx only appends to it), so its first hop must never
    be trusted for identity."""
    request = _make_request(
        {"x-real-ip": "203.0.113.9", "x-forwarded-for": "1.2.3.4, 203.0.113.9"}
    )
    assert get_client_ip(request) == "203.0.113.9"


def test_get_client_ip_ignores_spoofed_forwarded_for_without_real_ip():
    # Even without X-Real-IP present, a client-supplied X-Forwarded-For must
    # not be trusted for identity -- fall back to the direct TCP peer.
    request = _make_request({"x-forwarded-for": "1.2.3.4"}, client_host="10.0.0.5")
    assert get_client_ip(request) == "10.0.0.5"


def test_get_client_ip_falls_back_to_client_host_in_dev():
    request = _make_request({}, client_host="127.0.0.1")
    assert get_client_ip(request) == "127.0.0.1"


def test_get_client_ip_unknown_when_no_client_info():
    request = _make_request({}, client_host=None)
    assert get_client_ip(request) == "unknown"
