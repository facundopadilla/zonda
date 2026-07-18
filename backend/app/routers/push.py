"""Web push subscription management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import PushSubscription
from app.schemas import PushPublicKeyOut, PushSubscribeIn, PushUnsubscribeIn
from app.security import enforce_rate_limit, get_ip_hash

router = APIRouter(prefix="/push", tags=["push"])

# Per-client cap so a single client can't grow push_subscriptions unbounded
# with unique fake endpoints (each real device only ever needs one row).
MAX_SUBSCRIPTIONS_PER_CLIENT = 5


@router.get("/public-key", response_model=PushPublicKeyOut)
def get_public_key(settings: Settings = Depends(get_settings)) -> PushPublicKeyOut:
    return PushPublicKeyOut(key=settings.vapid_public_key)


@router.post("/subscribe", status_code=status.HTTP_201_CREATED)
def subscribe(
    payload: PushSubscribeIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip_hash: str = Depends(get_ip_hash),
) -> dict[str, str]:
    if not settings.vapid_public_key or not settings.vapid_private_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Las notificaciones push no están configuradas.",
        )

    enforce_rate_limit("push-subscribe", ip_hash, settings.rate_limit_actions_per_hour, window_seconds=3600)

    existing = db.query(PushSubscription).filter(PushSubscription.endpoint == payload.subscription.endpoint).first()
    categories_csv = ",".join(payload.categories)

    if existing is not None:
        existing.p256dh = payload.subscription.keys.p256dh
        existing.auth = payload.subscription.keys.auth
        existing.latitude = payload.lat
        existing.longitude = payload.lon
        existing.radius_km = payload.radius_km
        existing.categories = categories_csv
        existing.ip_hash = ip_hash
    else:
        current_count = (
            db.query(func.count(PushSubscription.id)).filter(PushSubscription.ip_hash == ip_hash).scalar() or 0
        )
        if current_count >= MAX_SUBSCRIPTIONS_PER_CLIENT:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Alcanzaste el máximo de suscripciones de notificaciones para este dispositivo.",
            )
        db.add(
            PushSubscription(
                endpoint=payload.subscription.endpoint,
                p256dh=payload.subscription.keys.p256dh,
                auth=payload.subscription.keys.auth,
                latitude=payload.lat,
                longitude=payload.lon,
                radius_km=payload.radius_km,
                categories=categories_csv,
                ip_hash=ip_hash,
            )
        )
    db.commit()
    return {"status": "subscribed"}


@router.delete("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(payload: PushUnsubscribeIn, db: Session = Depends(get_db)) -> None:
    db.query(PushSubscription).filter(PushSubscription.endpoint == payload.endpoint).delete()
    db.commit()
