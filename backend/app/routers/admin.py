"""Admin login and CSV export."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Admin, Report
from app.schemas import AdminLoginIn, AdminLoginOut
from app.security import (
    admin_required,
    create_access_token,
    enforce_rate_limit,
    get_client_ip,
    verify_password,
)

router = APIRouter(prefix="/admin", tags=["admin"])

# Cells starting with these characters can be interpreted as formulas by
# spreadsheet software (CSV formula injection). Prefix with a single quote
# to neutralize them when opened in Excel/Sheets/LibreOffice.
_DANGEROUS_PREFIXES = ("=", "+", "-", "@")


def _csv_safe(value: str | None) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _DANGEROUS_PREFIXES:
        return "'" + text
    return text


@router.post("/login", response_model=AdminLoginOut)
def login(
    payload: AdminLoginIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminLoginOut:
    client_ip = get_client_ip(request)
    enforce_rate_limit("admin_login", client_ip, settings.rate_limit_admin_login_per_minute, window_seconds=60)

    admin = db.query(Admin).filter(Admin.username == payload.username).first()
    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario o contraseña incorrectos.")

    token = create_access_token(subject=admin.username, settings=settings)
    return AdminLoginOut(access_token=token)


@router.get("/reports.csv")
def export_reports_csv(
    db: Session = Depends(get_db),
    _admin: str = Depends(admin_required),
) -> StreamingResponse:
    reports = db.query(Report).order_by(Report.created_at.desc()).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "category",
            "description",
            "severity",
            "latitude",
            "longitude",
            "address",
            "photo_url",
            "status",
            "confirmations",
            "resolved_votes",
            "created_at",
            "updated_at",
        ]
    )
    for r in reports:
        writer.writerow(
            [
                r.id,
                _csv_safe(r.category),
                _csv_safe(r.description),
                _csv_safe(r.severity),
                r.latitude,
                r.longitude,
                _csv_safe(r.address),
                _csv_safe(r.photo_url),
                _csv_safe(r.status),
                r.confirmations,
                r.resolved_votes,
                r.created_at.isoformat().replace("+00:00", "Z"),
                r.updated_at.isoformat().replace("+00:00", "Z"),
            ]
        )

    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=zonda-reports.csv"},
    )
