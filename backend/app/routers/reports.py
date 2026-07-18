"""Report listing, creation, retrieval, admin update/delete, confirm/resolve votes."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Category, Report, ReportAction
from app.schemas import ConfirmOut, ReportOut, ReportUpdate, ResolveOut
from app.security import admin_required, enforce_rate_limit, get_ip_hash
from app.services.photos import save_photo
from app.services.push import notify_matching_subscriptions

router = APIRouter(tags=["reports"])

VALID_SEVERITIES = {"low", "medium", "high", "critical"}
VALID_STATUSES = {"pending", "verified", "resolved", "dismissed"}

# Contract bounding box for Salta province (generous).
LAT_MIN, LAT_MAX = -26.9, -21.6
LON_MIN, LON_MAX = -69.0, -61.6

ANTI_SPAM_RADIUS_METERS = 150.0
ANTI_SPAM_WINDOW_MINUTES = 10
RESOLVE_VOTES_THRESHOLD = 3


def _validate_coordinates(latitude: float, longitude: float) -> None:
    if not (LAT_MIN <= latitude <= LAT_MAX) or not (LON_MIN <= longitude <= LON_MAX):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Las coordenadas están fuera de la provincia de Salta.",
        )


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    import math

    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@router.get("/reports", response_model=list[ReportOut])
def list_reports(
    category: str | None = None,
    hours: int | None = None,
    status_: str | None = Query(default=None, alias="status"),
    limit: int = 500,
    db: Session = Depends(get_db),
) -> list[Report]:
    query = db.query(Report)

    if category:
        query = query.filter(Report.category == category)
    if status_:
        query = query.filter(Report.status == status_)
    if hours:
        since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
        query = query.filter(Report.created_at >= since)

    limit = max(1, min(limit, 500))
    return query.order_by(Report.created_at.desc()).limit(limit).all()


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def create_report(
    request: Request,
    background_tasks: BackgroundTasks,
    category: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    severity: str = Form("medium"),
    description: str | None = Form(None),
    address: str | None = Form(None),
    photo: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Report:
    ip_hash = get_ip_hash(request, settings)
    enforce_rate_limit(
        "create_report",
        ip_hash,
        settings.rate_limit_create_report_per_hour,
        window_seconds=3600,
    )

    cat = db.query(Category).filter(Category.slug == category).first()
    if cat is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Categoría inválida.",
        )

    if severity not in VALID_SEVERITIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Severidad inválida.",
        )

    _validate_coordinates(latitude, longitude)

    if description is not None and len(description) > 500:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La descripción no puede superar los 500 caracteres.",
        )
    if address is not None and len(address) > 300:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La dirección no puede superar los 300 caracteres.",
        )

    # Anti-spam: same ip_hash + same category + within 150m + last 10 minutes.
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=ANTI_SPAM_WINDOW_MINUTES)
    recent_reports = (
        db.query(Report)
        .filter(Report.ip_hash == ip_hash, Report.category == category, Report.created_at >= since)
        .all()
    )
    for existing in recent_reports:
        if _haversine_meters(existing.latitude, existing.longitude, latitude, longitude) <= ANTI_SPAM_RADIUS_METERS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya reportaste algo similar en esta zona hace poco.",
            )

    photo_url: str | None = None
    if photo is not None and photo.filename:
        photo_url = await save_photo(photo, settings.uploads_dir)

    report = Report(
        category=category,
        description=description,
        severity=severity,
        latitude=latitude,
        longitude=longitude,
        address=address,
        photo_url=photo_url,
        status="pending",
        confirmations=0,
        resolved_votes=0,
        ip_hash=ip_hash,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    background_tasks.add_task(
        notify_matching_subscriptions,
        report.id,
        report.category,
        report.latitude,
        report.longitude,
        report.address,
        report.description,
        cat.name,
        settings,
    )

    return report


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db)) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reporte no encontrado.")
    return report


@router.put("/reports/{report_id}", response_model=ReportOut)
def update_report(
    report_id: int,
    payload: ReportUpdate,
    db: Session = Depends(get_db),
    _admin: str = Depends(admin_required),
) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reporte no encontrado.")

    data = payload.model_dump(exclude_unset=True)
    if "category" in data and data["category"] is not None:
        cat = db.query(Category).filter(Category.slug == data["category"]).first()
        if cat is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Categoría inválida.",
            )

    for field, value in data.items():
        setattr(report, field, value)

    db.commit()
    db.refresh(report)
    return report


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
    _admin: str = Depends(admin_required),
) -> None:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reporte no encontrado.")
    db.delete(report)
    db.commit()


@router.post("/reports/{report_id}/confirm", response_model=ConfirmOut)
def confirm_report(
    report_id: int,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ConfirmOut:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reporte no encontrado.")

    ip_hash = get_ip_hash(request, settings)
    enforce_rate_limit("actions", ip_hash, settings.rate_limit_actions_per_hour, window_seconds=3600)

    existing_action = (
        db.query(ReportAction)
        .filter(ReportAction.report_id == report_id, ReportAction.ip_hash == ip_hash, ReportAction.action == "confirm")
        .first()
    )
    if existing_action is None:
        db.add(ReportAction(report_id=report_id, ip_hash=ip_hash, action="confirm"))
        report.confirmations += 1
        db.commit()
        db.refresh(report)

    return ConfirmOut(confirmations=report.confirmations)


@router.post("/reports/{report_id}/resolve", response_model=ResolveOut)
def resolve_report(
    report_id: int,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ResolveOut:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reporte no encontrado.")

    ip_hash = get_ip_hash(request, settings)
    enforce_rate_limit("actions", ip_hash, settings.rate_limit_actions_per_hour, window_seconds=3600)

    existing_action = (
        db.query(ReportAction)
        .filter(ReportAction.report_id == report_id, ReportAction.ip_hash == ip_hash, ReportAction.action == "resolve")
        .first()
    )
    if existing_action is None:
        db.add(ReportAction(report_id=report_id, ip_hash=ip_hash, action="resolve"))
        report.resolved_votes += 1
        if report.resolved_votes >= RESOLVE_VOTES_THRESHOLD:
            report.status = "resolved"
        db.commit()
        db.refresh(report)

    return ResolveOut(resolved_votes=report.resolved_votes, status=report.status)
