"""Password hashing, JWT auth, ip hashing, and an in-memory sliding-window rate limiter.

Rate limiting is per-process (in-memory dict), which is fine for the target
deployment of <=2 uvicorn workers on a single VPS. If workers are scaled up,
this would need a shared store (e.g. SQLite table or Redis) instead.
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings

_bearer_scheme = HTTPBearer(auto_error=False)


# --------------------------------------------------------------------------
# Password hashing
# --------------------------------------------------------------------------


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


# --------------------------------------------------------------------------
# JWT
# --------------------------------------------------------------------------


def create_access_token(subject: str, settings: Settings) -> str:
    import datetime as dt

    now = dt.datetime.now(dt.timezone.utc)
    payload = {
        "sub": subject,
        "iat": now,
        "exp": now + dt.timedelta(hours=settings.jwt_expiry_hours),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])


def admin_required(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    try:
        payload = decode_access_token(credentials.credentials, settings)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired token")
    return payload.get("sub", "")


# --------------------------------------------------------------------------
# IP hashing
# --------------------------------------------------------------------------


def get_client_ip(request: Request) -> str:
    """Resolve the real client IP for rate-limiting / anti-spam identity.

    Behind nginx (see deploy/nginx-zonda.conf), the proxy sets:
      - X-Real-IP: $remote_addr (the true peer IP nginx observed, not
        client-settable)
      - X-Forwarded-For: $proxy_add_x_forwarded_for (APPENDS the true peer
        IP to whatever the client already sent, so a spoofed
        "X-Forwarded-For: 1.2.3.4" arrives as "1.2.3.4, <real-ip>")

    We must never trust the first XFF hop (fully attacker-controlled).
    X-Real-IP is nginx-authored and safe to trust directly. Only fall back to
    request.client.host (the direct TCP peer, e.g. in dev with no proxy).
    """
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host
    return "unknown"


def compute_ip_hash(client_ip: str, settings: Settings) -> str:
    digest = hashlib.sha256((settings.secret_key + client_ip).encode("utf-8")).hexdigest()
    return digest[:32]


def get_ip_hash(request: Request, settings: Settings = Depends(get_settings)) -> str:
    return compute_ip_hash(get_client_ip(request), settings)


# --------------------------------------------------------------------------
# In-memory sliding-window rate limiter
# --------------------------------------------------------------------------


class RateLimiter:
    """Simple sliding-window rate limiter keyed by (bucket, key).

    Per-process only — see module docstring. Thread-safe via a single lock;
    contention is not a concern at this scale.
    """

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, bucket: str, key: str, limit: int, window_seconds: float) -> float | None:
        """Returns None if allowed, or seconds-until-retry if rate-limited."""
        now = time.monotonic()
        map_key = (bucket, key)
        with self._lock:
            hits = self._hits[map_key]
            cutoff = now - window_seconds
            while hits and hits[0] < cutoff:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = hits[0] + window_seconds - now
                return max(retry_after, 0.0)
            hits.append(now)
            return None

    def _sweep_expired(self, window_seconds: float) -> None:
        """Drop keys whose deque has fully expired, so the per-IP key set
        doesn't grow unbounded over a long-running process (mobile carrier
        NAT churn means many distinct, short-lived client IPs)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            empty_keys = [k for k, hits in self._hits.items() if not hits or hits[-1] < cutoff]
            for k in empty_keys:
                del self._hits[k]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = RateLimiter()

_sweep_call_count = 0
_SWEEP_EVERY_N_CALLS = 500


def enforce_rate_limit(bucket: str, key: str, limit: int, window_seconds: float) -> None:
    global _sweep_call_count
    retry_after = rate_limiter.check(bucket, key, limit, window_seconds)

    # Opportunistic cleanup: every Nth call, sweep keys whose window has
    # fully expired so distinct-IP churn (mobile carrier NAT, scanners)
    # doesn't grow _hits unbounded over a long-running process.
    _sweep_call_count += 1
    if _sweep_call_count >= _SWEEP_EVERY_N_CALLS:
        _sweep_call_count = 0
        rate_limiter._sweep_expired(window_seconds)

    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiadas solicitudes. Intentá de nuevo en unos instantes.",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )
