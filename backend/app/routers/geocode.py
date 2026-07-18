"""Server-side Nominatim proxy: search + reverse geocoding, cached and throttled.

Nominatim's usage policy requires a descriptive User-Agent and at most 1
request/second. We enforce the 1 req/s throttle process-wide (not just per
client) since it's a shared upstream budget, and cache results in-memory for
24h (max 500 entries, simple FIFO eviction) to avoid hammering the upstream
for repeated queries.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.config import Settings, get_settings
from app.security import enforce_rate_limit, get_client_ip
from app.schemas import GeocodeResult, ReverseGeocodeOut

router = APIRouter(prefix="/geocode", tags=["geocode"])

NOMINATIM_BASE_URL = "https://nominatim.openstreetmap.org"
USER_AGENT = "zonda-salta/1.0 (citizen emergency reporting; contact: admin@example.com)"

# Salta province viewbox, biases (does not restrict) search results.
SALTA_VIEWBOX = "-68.8,-21.9,-62.0,-26.5"  # left,top,right,bottom

_CACHE_TTL_SECONDS = 24 * 60 * 60
_CACHE_MAX_ENTRIES = 500

_cache: OrderedDict[str, tuple[float, object]] = OrderedDict()
_cache_lock = threading.Lock()

_throttle_lock = threading.Lock()
_last_upstream_call = 0.0
_MIN_INTERVAL_SECONDS = 1.0


def _cache_get(key: str):
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            del _cache[key]
            return None
        _cache.move_to_end(key)
        return value


def _cache_set(key: str, value: object) -> None:
    with _cache_lock:
        _cache[key] = (time.monotonic() + _CACHE_TTL_SECONDS, value)
        _cache.move_to_end(key)
        while len(_cache) > _CACHE_MAX_ENTRIES:
            _cache.popitem(last=False)


def _throttle() -> None:
    """Enforce the 1 req/s upstream budget without holding the lock while
    sleeping — sleeping under the lock would serialize threadpool workers
    for up to a full second each, since these are sync endpoints that run in
    FastAPI's threadpool. Compute the wait, release, then sleep."""
    global _last_upstream_call
    with _throttle_lock:
        now = time.monotonic()
        elapsed = now - _last_upstream_call
        wait = max(_MIN_INTERVAL_SECONDS - elapsed, 0.0)
        _last_upstream_call = now + wait
    if wait > 0:
        time.sleep(wait)


@router.get("/search", response_model=list[GeocodeResult])
def geocode_search(
    request: Request,
    q: str = Query(..., min_length=1),
    settings: Settings = Depends(get_settings),
) -> list[GeocodeResult]:
    enforce_rate_limit("geocode", get_client_ip(request), settings.rate_limit_geocode_per_minute, window_seconds=60)

    cache_key = f"search:{q.strip().lower()}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached  # type: ignore[return-value]

    _throttle()
    try:
        response = httpx.get(
            f"{NOMINATIM_BASE_URL}/search",
            params={
                "q": q,
                "format": "jsonv2",
                "limit": 10,
                "viewbox": SALTA_VIEWBOX,
                "bounded": 0,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=10.0,
        )
        response.raise_for_status()
        raw_results = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo consultar el servicio de mapas.",
        ) from exc

    results = [
        GeocodeResult(display_name=item["display_name"], lat=float(item["lat"]), lon=float(item["lon"]))
        for item in raw_results
    ]
    _cache_set(cache_key, results)
    return results


@router.get("/reverse", response_model=ReverseGeocodeOut)
def geocode_reverse(
    request: Request,
    lat: float = Query(...),
    lon: float = Query(...),
    settings: Settings = Depends(get_settings),
) -> ReverseGeocodeOut:
    enforce_rate_limit("geocode", get_client_ip(request), settings.rate_limit_geocode_per_minute, window_seconds=60)

    cache_key = f"reverse:{lat:.5f},{lon:.5f}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached  # type: ignore[return-value]

    _throttle()
    try:
        response = httpx.get(
            f"{NOMINATIM_BASE_URL}/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2"},
            headers={"User-Agent": USER_AGENT},
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo consultar el servicio de mapas.",
        ) from exc

    address = data.get("display_name") if isinstance(data, dict) else None
    result = ReverseGeocodeOut(address=address)
    _cache_set(cache_key, result)
    return result
