"""Seed categories and bootstrap admin account on startup."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Admin, Category
from app.security import hash_password

CATEGORIES: list[dict[str, str]] = [
    {"slug": "incendio", "name": "Incendio", "icon": "🔥", "color": "#EF4444"},
    {"slug": "incendio-forestal", "name": "Incendio forestal", "icon": "🌲", "color": "#DC2626"},
    {"slug": "incendio-urbano", "name": "Incendio urbano", "icon": "🏠", "color": "#F97316"},
    {"slug": "humo", "name": "Humo", "icon": "💨", "color": "#6B7280"},
    {"slug": "poste-caido", "name": "Poste caído", "icon": "⚡", "color": "#EAB308"},
    {"slug": "arbol-caido", "name": "Árbol caído", "icon": "🌳", "color": "#16A34A"},
    {"slug": "cable-tension", "name": "Cable con tensión", "icon": "🔌", "color": "#F59E0B"},
    {"slug": "corte-calle", "name": "Corte de calle", "icon": "🚧", "color": "#FB923C"},
    {"slug": "corte-ruta", "name": "Corte de ruta", "icon": "🛣️", "color": "#A16207"},
    {"slug": "accidente", "name": "Accidente", "icon": "🚗", "color": "#3B82F6"},
    {"slug": "corte-energia", "name": "Corte de energía", "icon": "🔦", "color": "#8B5CF6"},
    {"slug": "animal-suelto", "name": "Animal suelto", "icon": "🐄", "color": "#10B981"},
    {"slug": "animal-herido", "name": "Animal herido", "icon": "🐾", "color": "#EC4899"},
    {"slug": "otro", "name": "Otro", "icon": "❗", "color": "#64748B"},
]


def seed_categories(db: Session) -> None:
    existing_slugs = {row.slug for row in db.query(Category.slug).all()}
    for cat in CATEGORIES:
        if cat["slug"] not in existing_slugs:
            db.add(Category(**cat))
    db.commit()


def seed_admin(db: Session, settings: Settings) -> None:
    existing = db.query(Admin).filter(Admin.username == settings.admin_username).first()
    if existing is not None:
        return
    admin = Admin(
        username=settings.admin_username,
        password_hash=hash_password(settings.admin_password),
    )
    db.add(admin)
    db.commit()


def run_seed(db: Session, settings: Settings) -> None:
    seed_categories(db)
    seed_admin(db, settings)
