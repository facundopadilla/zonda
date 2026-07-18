"""NASA FIRMS satellite fire hotspots: status + hotspot listing, cached and throttled."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.config import Settings, get_settings
from app.schemas import FirmsHotspotsOut, FirmsStatusOut
from app.security import enforce_rate_limit, get_client_ip
from app.services.firms import FirmsUpstreamError, get_hotspots

router = APIRouter(prefix="/firms", tags=["firms"])

VALID_HOURS = (24, 48, 72)


@router.get("/status", response_model=FirmsStatusOut)
def firms_status(settings: Settings = Depends(get_settings)) -> FirmsStatusOut:
    return FirmsStatusOut(enabled=bool(settings.firms_map_key))


@router.get("/hotspots", response_model=FirmsHotspotsOut)
def firms_hotspots(
    request: Request,
    hours: int = Query(default=24),
    settings: Settings = Depends(get_settings),
) -> FirmsHotspotsOut:
    if hours not in VALID_HOURS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El parámetro hours debe ser 24, 48 o 72.",
        )

    if not settings.firms_map_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Los focos satelitales no están configurados.",
        )

    enforce_rate_limit("firms", get_client_ip(request), settings.rate_limit_firms_per_minute, window_seconds=60)

    try:
        updated_at, hotspots = get_hotspots(settings, hours)
    except FirmsUpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo consultar el servicio de focos satelitales.",
        ) from exc

    return FirmsHotspotsOut(updated_at=updated_at, hotspots=hotspots)
