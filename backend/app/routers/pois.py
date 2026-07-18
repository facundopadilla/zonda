"""Points of interest (fire stations, police stations, veterinary clinics)
sourced from OpenStreetMap via the Overpass API, cached and throttled."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.config import Settings, get_settings
from app.schemas import PoisOut
from app.security import enforce_rate_limit, get_client_ip
from app.services.pois import PoisUpstreamError, get_pois

router = APIRouter(tags=["pois"])


@router.get("/pois", response_model=PoisOut)
def pois(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> PoisOut:
    enforce_rate_limit("pois", get_client_ip(request), settings.rate_limit_pois_per_minute, window_seconds=60)

    try:
        updated_at, poi_list = get_pois(settings)
    except PoisUpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No pudimos obtener los puntos de interés.",
        ) from exc

    return PoisOut(updated_at=updated_at, pois=poi_list)
