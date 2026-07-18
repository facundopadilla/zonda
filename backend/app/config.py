"""Application settings, loaded from environment variables prefixed with ZONDA_."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Well-known insecure defaults. Never valid in production — if these reach a
# non-dev environment it means .env is missing/misconfigured on the VPS.
INSECURE_SECRET_KEY = "dev-secret-change-me"
INSECURE_ADMIN_PASSWORD = "change-me-please"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ZONDA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # "development" (default, permissive) or "production" (rejects insecure
    # defaults at boot). Set ZONDA_ENV=production in the systemd unit / .env.
    env: str = "development"

    secret_key: str = INSECURE_SECRET_KEY

    admin_username: str = "admin"
    admin_password: str = INSECURE_ADMIN_PASSWORD

    db_path: str = "./data/zonda.db"
    uploads_dir: str = "./data/uploads"

    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_claim_email: str = "mailto:admin@example.com"

    # NASA FIRMS (satellite fire hotspots). Leave ZONDA_FIRMS_MAP_KEY empty to
    # disable the feature entirely. Get a free key at
    # https://firms.modaps.eosdis.nasa.gov/api/map_key/
    firms_map_key: str | None = None
    firms_sources: str = "VIIRS_SNPP_NRT,VIIRS_NOAA20_NRT"
    # NASA publishes NRT detections with 1-3 h latency; 60 s keeps us near the
    # practical freshness ceiling at ~20-40 of the 5000/10 min key budget.
    firms_cache_ttl_seconds: int = 60
    # Fire-history matching: detections within this radius of an existing
    # active fire are treated as the same ongoing fire across satellite passes.
    firms_match_radius_km: float = 1.0
    # An active fire with no re-seen detection for this many hours is
    # considered extinguished (see app.services.fire_history).
    firms_extinguished_grace_hours: int = 12

    # OpenStreetMap (Overpass API) points of interest: fire stations, police
    # stations, veterinary clinics for Salta province. POIs change rarely, so
    # a long TTL keeps Overpass load low.
    pois_cache_ttl_seconds: int = 86400

    # Comma-separated list; empty in production (same-origin via nginx).
    cors_origins: str = ""

    # Rate limits (tunable so tests can tighten/loosen them).
    rate_limit_create_report_per_hour: int = 5
    rate_limit_actions_per_hour: int = 30
    rate_limit_geocode_per_minute: int = 30
    rate_limit_admin_login_per_minute: int = 10
    rate_limit_firms_per_minute: int = 30
    rate_limit_pois_per_minute: int = 30
    # Shared budget per client IP for ALL /api requests. Kept generous because
    # mobile carrier-grade NAT means several distinct citizens legitimately
    # share one public IP; the 20s report-list poll plus stats/geocode/actions
    # traffic from multiple such users must not throttle each other during a
    # real Zonda event (exactly when the app matters most).
    rate_limit_global_per_minute: int = 300

    jwt_algorithm: str = "HS256"
    jwt_expiry_hours: int = 12

    @field_validator("vapid_public_key", "vapid_private_key", mode="before")
    @classmethod
    def _blank_vapid_key_to_none(cls, value: str | None) -> str | None:
        """An empty ZONDA_VAPID_* env var (the documented way to disable push)
        must resolve to None, not "", so callers can rely on falsy-check ==
        "not configured" and the /api/push/public-key contract (key: string|null)."""
        if value is None or value == "":
            return None
        return value

    @field_validator("firms_map_key", mode="before")
    @classmethod
    def _blank_firms_key_to_none(cls, value: str | None) -> str | None:
        """An empty ZONDA_FIRMS_MAP_KEY (the documented way to disable the
        feature) must resolve to None, not "", so callers can rely on a
        falsy-check == "not configured" for the /api/firms/status contract."""
        if value is None or value == "":
            return None
        return value

    @property
    def firms_source_list(self) -> list[str]:
        return [s.strip() for s in self.firms_sources.split(",") if s.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.env.strip().lower() == "production"

    def validate_production_secrets(self) -> None:
        """Refuse to boot in production with known-public default secrets.

        Without this, a missing/misconfigured .env on the VPS would silently
        sign admin JWTs with a key an attacker already knows (it ships in
        env.example.txt), letting them forge admin tokens offline.
        """
        if not self.is_production:
            return
        if self.secret_key == INSECURE_SECRET_KEY:
            raise RuntimeError(
                "ZONDA_SECRET_KEY is set to the insecure default in a production "
                "environment (ZONDA_ENV=production). Refusing to start. Set a "
                "unique, random ZONDA_SECRET_KEY."
            )
        if self.admin_password == INSECURE_ADMIN_PASSWORD:
            raise RuntimeError(
                "ZONDA_ADMIN_PASSWORD is set to the insecure default in a "
                "production environment (ZONDA_ENV=production). Refusing to "
                "start. Set a unique ZONDA_ADMIN_PASSWORD."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
