"""Zonda FastAPI application factory."""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import get_db, init_db
from app.routers import admin, fire_history, firms, geocode, meta, pois, push, reports
from app.security import enforce_rate_limit, get_client_ip
from app.seed import run_seed


def _configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            '{"timestamp": "%(asctime)s", "level": "%(levelname)s", '
            '"logger": "%(name)s", "message": "%(message)s"}'
        )
    )
    root_logger = logging.getLogger("zonda")
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(handler)


def create_app() -> FastAPI:
    _configure_logging()
    settings = get_settings()
    settings.validate_production_secrets()

    app = FastAPI(title="Zonda API", version="1.0.0")

    app.add_middleware(GZipMiddleware, minimum_size=500)

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self)"
        return response

    @app.middleware("http")
    async def global_rate_limit_middleware(request: Request, call_next):
        client_ip = get_client_ip(request)
        try:
            enforce_rate_limit(
                "global",
                client_ip,
                get_settings().rate_limit_global_per_minute,
                window_seconds=60,
            )
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=exc.headers or {},
            )
        return await call_next(request)

    @app.on_event("startup")
    def _startup() -> None:
        init_db()
        db = next(get_db())
        try:
            run_seed(db, settings)
        finally:
            db.close()

    os.makedirs(settings.uploads_dir, exist_ok=True)
    app.mount("/api/uploads", StaticFiles(directory=settings.uploads_dir), name="uploads")

    app.include_router(meta.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(geocode.router, prefix="/api")
    app.include_router(firms.router, prefix="/api")
    app.include_router(pois.router, prefix="/api")
    app.include_router(push.router, prefix="/api")
    app.include_router(fire_history.router, prefix="/api")

    return app


app = create_app()
