"""OpenStreetMap (Overpass API) points of interest integration.

Fetches fire stations, police stations, and veterinary clinics within the
Salta province bbox and caches the result in-memory (TTL from settings).
POIs change rarely, so a long TTL keeps Overpass load minimal.

On upstream failure (timeout, non-200, malformed JSON) we serve the last good
cached copy if one exists (stale-but-available beats a hard failure),
otherwise we raise so the router can return 502. Individual malformed
elements are skipped rather than failing the whole fetch.
"""

from __future__ import annotations

import datetime as dt
import logging
import threading

import httpx

from app.config import Settings
from app.routers.reports import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from app.schemas import PoiOut

logger = logging.getLogger("zonda.pois")

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
_REQUEST_TIMEOUT_SECONDS = 30.0
_USER_AGENT = "zonda-salta/1.0"

_AMENITY_TO_KIND = {
    "fire_station": "bomberos",
    "police": "policia",
    "veterinary": "veterinarias",
}

_KIND_FALLBACK_NAME = {
    "bomberos": "Bomberos",
    "policia": "Policía",
    "veterinarias": "Veterinaria",
}


class PoisUpstreamError(RuntimeError):
    """Raised when the upstream fetch fails and no stale cache is available."""


def _build_query(south: float, west: float, north: float, east: float) -> str:
    bbox = f"{south},{west},{north},{east}"
    return (
        "[out:json][timeout:25];\n"
        "( nwr[\"amenity\"=\"fire_station\"](" + bbox + ");\n"
        "  nwr[\"amenity\"=\"police\"](" + bbox + ");\n"
        "  nwr[\"amenity\"=\"veterinary\"](" + bbox + "); );\n"
        "out center tags;"
    )


def _compose_address(tags: dict) -> str | None:
    street = (tags.get("addr:street") or "").strip()
    if not street:
        return None
    housenumber = (tags.get("addr:housenumber") or "").strip()
    if housenumber:
        return f"{street} {housenumber}"
    return street


def _resolve_phone(tags: dict) -> str | None:
    phone = (tags.get("phone") or "").strip()
    if phone:
        return phone
    contact_phone = (tags.get("contact:phone") or "").strip()
    if contact_phone:
        return contact_phone
    return None


def _parse_element(element: dict) -> PoiOut | None:
    element_type = element.get("type")
    if element_type == "node":
        prefix = "n"
        latitude = element.get("lat")
        longitude = element.get("lon")
    elif element_type in ("way", "relation"):
        prefix = "w" if element_type == "way" else "r"
        center = element.get("center")
        if not center:
            return None
        latitude = center.get("lat")
        longitude = center.get("lon")
    else:
        return None

    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return None

    tags = element.get("tags") or {}
    amenity = tags.get("amenity")
    kind = _AMENITY_TO_KIND.get(amenity)
    if kind is None:
        return None

    element_id = element.get("id")
    if element_id is None:
        return None
    poi_id = f"{prefix}{element_id}"

    name = (tags.get("name") or "").strip() or _KIND_FALLBACK_NAME[kind]

    return PoiOut(
        id=poi_id,
        kind=kind,  # type: ignore[arg-type]
        name=name,
        latitude=latitude,
        longitude=longitude,
        address=_compose_address(tags),
        phone=_resolve_phone(tags),
    )


def _parse_elements(elements: list[dict]) -> list[PoiOut]:
    pois: list[PoiOut] = []
    seen: set[str] = set()
    for element in elements:
        try:
            poi = _parse_element(element)
        except Exception:  # noqa: BLE001 - never let one bad element kill the fetch
            logger.warning("pois: skipping malformed element")
            continue
        if poi is None:
            continue
        if poi.id in seen:
            continue
        seen.add(poi.id)
        pois.append(poi)
    return pois


def _fetch_overpass(query: str) -> dict:
    response = httpx.post(
        OVERPASS_URL,
        data={"data": query},
        headers={"User-Agent": _USER_AGENT},
        timeout=_REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json()


class PoisCache:
    """In-memory cache for the full POI list, TTL from settings.

    Also retains the last successfully fetched entry indefinitely so it can
    be served stale on upstream failure, independent of the TTL-based
    freshness cache.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fresh: tuple[float, str, list[PoiOut]] | None = None
        self._stale: tuple[str, list[PoiOut]] | None = None

    def get_fresh(self, ttl_seconds: int):
        import time

        with self._lock:
            if self._fresh is None:
                return None
            fetched_monotonic, updated_at, pois = self._fresh
            if time.monotonic() - fetched_monotonic > ttl_seconds:
                return None
            return updated_at, pois

    def set(self, updated_at: str, pois: list[PoiOut]) -> None:
        import time

        with self._lock:
            self._fresh = (time.monotonic(), updated_at, pois)
            self._stale = (updated_at, pois)

    def get_stale(self):
        with self._lock:
            return self._stale

    def reset(self) -> None:
        with self._lock:
            self._fresh = None
            self._stale = None


pois_cache = PoisCache()


def get_pois(settings: Settings) -> tuple[str, list[PoiOut]]:
    """Returns (updated_at ISO-8601 UTC Z, pois) for the Salta province bbox.

    Raises PoisUpstreamError if the upstream fetch fails and there is no
    stale cache to fall back on. Caller (router) is expected to translate
    that into a 502.
    """
    cached = pois_cache.get_fresh(settings.pois_cache_ttl_seconds)
    if cached is not None:
        return cached

    query = _build_query(LAT_MIN, LON_MIN, LAT_MAX, LON_MAX)

    try:
        payload = _fetch_overpass(query)
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        # Do not log str(exc): it may render the full request URL/body.
        # Log only the exception type (and status code when available),
        # matching the defensive logging discipline used in app.services.firms.
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        logger.warning(
            "pois: upstream fetch failed: %s (status=%s)",
            type(exc).__name__,
            status_code,
        )
        stale = pois_cache.get_stale()
        if stale is not None:
            return stale
        raise PoisUpstreamError("POIs upstream fetch failed") from exc

    elements = payload.get("elements") or []
    pois = _parse_elements(elements)
    updated_at = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    pois_cache.set(updated_at, pois)
    return updated_at, pois
