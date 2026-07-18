"""Health check, categories listing, and aggregate stats."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, Report
from app.schemas import CategoryOut, StatsOut

router = APIRouter(tags=["meta"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    return db.query(Category).order_by(Category.slug).all()


@router.get("/stats", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)) -> StatsOut:
    total = db.query(func.count(Report.id)).scalar() or 0

    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=24)
    last_24h = db.query(func.count(Report.id)).filter(Report.created_at >= since).scalar() or 0

    by_category_rows = db.query(Report.category, func.count(Report.id)).group_by(Report.category).all()
    by_category = {category: count for category, count in by_category_rows}

    by_status_rows = db.query(Report.status, func.count(Report.id)).group_by(Report.status).all()
    by_status = {status_: count for status_, count in by_status_rows}

    return StatsOut(total=total, last_24h=last_24h, by_category=by_category, by_status=by_status)
