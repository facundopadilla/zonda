"""Tests for production secret validation in app.config.Settings."""

from __future__ import annotations

import pytest

from app.config import INSECURE_ADMIN_PASSWORD, INSECURE_SECRET_KEY, Settings


def test_development_allows_insecure_defaults():
    settings = Settings(env="development")
    settings.validate_production_secrets()  # must not raise


def test_production_rejects_default_secret_key():
    settings = Settings(env="production", secret_key=INSECURE_SECRET_KEY, admin_password="a-real-password")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        settings.validate_production_secrets()


def test_production_rejects_default_admin_password():
    settings = Settings(env="production", secret_key="a-real-secret", admin_password=INSECURE_ADMIN_PASSWORD)
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        settings.validate_production_secrets()


def test_production_allows_real_secrets():
    settings = Settings(env="production", secret_key="a-real-secret", admin_password="a-real-password")
    settings.validate_production_secrets()  # must not raise


def test_env_is_case_insensitive():
    settings = Settings(env="PRODUCTION", secret_key=INSECURE_SECRET_KEY, admin_password="a-real-password")
    with pytest.raises(RuntimeError):
        settings.validate_production_secrets()
