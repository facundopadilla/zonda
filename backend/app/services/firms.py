"""NASA FIRMS (Fire Information for Resource Management System) integration.

Fetches active fire/thermal-anomaly hotspots detected by VIIRS (and
optionally MODIS) satellite passes, restricted to the Salta province bbox,
and caches the merged result in-memory (TTL from settings) to stay well
under FIRMS' 5000 transactions / 10 min budget.

On upstream failure (timeout, non-200, malformed CSV) we serve the last good
cached copy if one exists (stale-but-available beats a hard failure during
an actual wildfire event), otherwise we raise so the router can return 502.
Individual malformed CSV rows are skipped rather than failing the whole
fetch — a single bad satellite record must never take down the feature.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import logging
import threading
from urllib.parse import quote

import httpx

from app.config import Settings
from app.routers.reports import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from app.schemas import FirmsHotspotOut

logger = logging.getLogger("zonda.firms")

FIRMS_BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
_REQUEST_TIMEOUT_SECONDS = 15.0

# VIIRS confidence is a letter (l/n/h); MODIS confidence is numeric 0-100.
_LETTER_CONFIDENCE = {"l": "low", "n": "nominal", "h": "high"}


class FirmsUpstreamError(RuntimeError):
    """Raised when the upstream fetch fails and no stale cache is available."""


def _map_confidence(raw: str) -> str:
    raw = (raw or "").strip().lower()
    if raw in _LETTER_CONFIDENCE:
        return _LETTER_CONFIDENCE[raw]
    try:
        numeric = float(raw)
    except ValueError:
        return "nominal"
    if numeric < 30:
        return "low"
    if numeric < 80:
        return "nominal"
    return "high"


def _hotspot_id(latitude: float, longitude: float, acq_date: str, acq_time: str, satellite: str) -> str:
    raw = f"{latitude:.5f},{longitude:.5f},{acq_date},{acq_time},{satellite}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _parse_row(row: dict[str, str]) -> FirmsHotspotOut | None:
    try:
        latitude = float(row["latitude"])
        longitude = float(row["longitude"])
    except (KeyError, ValueError, TypeError):
        return None

    if not (LAT_MIN <= latitude <= LAT_MAX) or not (LON_MIN <= longitude <= LON_MAX):
        return None

    acq_date = (row.get("acq_date") or "").strip()
    acq_time_raw = (row.get("acq_time") or "").strip()
    if not acq_date or not acq_time_raw:
        return None
    acq_time = acq_time_raw.zfill(4)

    try:
        acquired_at = dt.datetime.strptime(f"{acq_date} {acq_time}", "%Y-%m-%d %H%M").replace(
            tzinfo=dt.timezone.utc
        )
    except ValueError:
        return None

    satellite = (row.get("satellite") or "").strip()
    daynight_raw = (row.get("daynight") or "").strip().upper()
    daynight = daynight_raw if daynight_raw in ("D", "N") else "D"

    frp: float | None
    try:
        frp = float(row["frp"]) if row.get("frp") not in (None, "") else None
    except (KeyError, ValueError, TypeError):
        frp = None

    brightness: float | None
    brightness_raw = row.get("bright_ti4", row.get("brightness"))
    try:
        brightness = float(brightness_raw) if brightness_raw not in (None, "") else None
    except (ValueError, TypeError):
        brightness = None

    confidence = _map_confidence(row.get("confidence", ""))

    return FirmsHotspotOut(
        id=_hotspot_id(latitude, longitude, acq_date, acq_time, satellite),
        latitude=latitude,
        longitude=longitude,
        frp=frp,
        brightness=brightness,
        confidence=confidence,  # type: ignore[arg-type]
        acquired_at=acquired_at.isoformat().replace("+00:00", "Z"),
        satellite=satellite,
        daynight=daynight,  # type: ignore[arg-type]
    )


def _fetch_source_csv(map_key: str, source: str, bbox: str, day_range: int) -> str:
    # Defense-in-depth: map_key/source are operator-controlled (env), not
    # attacker input, but URL-encode them anyway so a malformed configured
    # value (e.g. containing "/") cannot silently alter the request path.
    url = f"{FIRMS_BASE_URL}/{quote(map_key, safe='')}/{quote(source, safe='')}/{bbox}/{day_range}"
    response = httpx.get(url, timeout=_REQUEST_TIMEOUT_SECONDS, follow_redirects=True)
    response.raise_for_status()
    return response.text


def _parse_csv(text: str) -> list[FirmsHotspotOut]:
    hotspots: list[FirmsHotspotOut] = []
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        try:
            hotspot = _parse_row(row)
        except Exception:  # noqa: BLE001 - never let one bad row kill the fetch
            logger.warning("firms: skipping malformed row: %r", row)
            continue
        if hotspot is not None:
            hotspots.append(hotspot)
    return hotspots


class FirmsCache:
    """In-memory cache keyed by (sources tuple, day_range), TTL from settings.

    Also retains the last successfully fetched entry per key indefinitely so
    it can be served stale on upstream failure, independent of the TTL-based
    freshness cache.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fresh: dict[tuple[tuple[str, ...], int], tuple[float, str, list[FirmsHotspotOut]]] = {}
        self._stale: dict[tuple[tuple[str, ...], int], tuple[str, list[FirmsHotspotOut]]] = {}

    def get_fresh(self, key: tuple[tuple[str, ...], int], ttl_seconds: int):
        with self._lock:
            entry = self._fresh.get(key)
            if entry is None:
                return None
            fetched_monotonic, updated_at, hotspots = entry
            import time

            if time.monotonic() - fetched_monotonic > ttl_seconds:
                return None
            return updated_at, hotspots

    def set(self, key: tuple[tuple[str, ...], int], updated_at: str, hotspots: list[FirmsHotspotOut]) -> None:
        import time

        with self._lock:
            self._fresh[key] = (time.monotonic(), updated_at, hotspots)
            self._stale[key] = (updated_at, hotspots)

    def get_stale(self, key: tuple[tuple[str, ...], int]):
        with self._lock:
            return self._stale.get(key)

    def reset(self) -> None:
        with self._lock:
            self._fresh.clear()
            self._stale.clear()


firms_cache = FirmsCache()


def get_hotspots(settings: Settings, hours: int) -> tuple[str, list[FirmsHotspotOut]]:
    """Returns (updated_at ISO-8601 UTC Z, hotspots) for the given time window.

    Raises FirmsUpstreamError if the upstream fetch fails and there is no
    stale cache to fall back on. Caller (router) is expected to translate
    that into a 502.
    """
    if not settings.firms_map_key:
        raise FirmsUpstreamError("FIRMS is not configured")

    day_range = max(1, min((hours + 23) // 24, 5))
    sources = tuple(settings.firms_source_list)
    cache_key = (sources, day_range)

    cached = firms_cache.get_fresh(cache_key, settings.firms_cache_ttl_seconds)
    if cached is not None:
        updated_at, hotspots = cached
        return updated_at, _filter_by_hours(hotspots, hours)

    bbox = f"{LON_MIN},{LAT_MIN},{LON_MAX},{LAT_MAX}"

    try:
        merged: dict[str, FirmsHotspotOut] = {}
        for source in sources:
            csv_text = _fetch_source_csv(settings.firms_map_key, source, bbox, day_range)
            for hotspot in _parse_csv(csv_text):
                merged[hotspot.id] = hotspot
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        # Do not log str(exc): httpx.HTTPStatusError renders the full request
        # URL, which embeds the FIRMS MAP_KEY in its path. Log only the
        # exception type (and status code when available) to avoid leaking
        # the secret into application logs.
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        logger.warning(
            "firms: upstream fetch failed: %s (status=%s)",
            type(exc).__name__,
            status_code,
        )
        stale = firms_cache.get_stale(cache_key)
        if stale is not None:
            updated_at, hotspots = stale
            return updated_at, _filter_by_hours(hotspots, hours)
        raise FirmsUpstreamError("FIRMS upstream fetch failed") from exc

    hotspots_sorted = sorted(merged.values(), key=lambda h: h.acquired_at, reverse=True)
    updated_at = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    firms_cache.set(cache_key, updated_at, hotspots_sorted)

    # Fire-history bookkeeping: only on a genuinely fresh upstream fetch+parse
    # (never on cache hits — returned above at line ~205 — nor on the
    # stale-fallback path above, which never reaches here). Fully isolated:
    # record_hotspots never raises, so a fire_history bug can't break hotspots.
    from app.services.fire_history import record_hotspots

    record_hotspots(hotspots_sorted)

    return updated_at, _filter_by_hours(hotspots_sorted, hours)


def _filter_by_hours(hotspots: list[FirmsHotspotOut], hours: int) -> list[FirmsHotspotOut]:
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    result = []
    for h in hotspots:
        try:
            acquired = dt.datetime.fromisoformat(h.acquired_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        if acquired >= cutoff:
            result.append(h)
    return result
