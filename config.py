"""Environment-based configuration for development and production."""

import os
from typing import List, Type

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _parse_bool(value: str, default: bool = False) -> bool:
    """Parse common string representations of booleans."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str) -> List[str]:
    """Parse a comma-separated CORS origin list."""
    return [origin.strip() for origin in (value or "").split(",") if origin.strip()]


_environment = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "development")).strip().lower()


class Config:
    """Shared application and integration settings."""

    APP_NAME: str = os.getenv("APP_NAME", "CityTwin AI")
    APP_VERSION: str = os.getenv("APP_VERSION", "0.9.0-phase9")
    ENV: str = _environment
    DEBUG: bool = _parse_bool(
        os.getenv("FLASK_DEBUG"),
        default=_environment not in {"production", "prod"},
    )
    SECRET_KEY: str = os.getenv(
        "SECRET_KEY",
        "" if _environment in {"production", "prod"} else "dev-insecure-fallback-key-change-in-prod",
    )
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "5000"))
    CORS_ORIGINS: List[str] = _parse_origins(os.getenv("CORS_ORIGINS", ""))
    FRONTEND_DIR: str = os.path.join(BASE_DIR, "frontend")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
    MAX_CONTENT_LENGTH: int = int(os.getenv("MAX_CONTENT_LENGTH", str(1024 * 1024)))
    OPERATIONS_CACHE_TTL_SECONDS: int = int(os.getenv("OPERATIONS_CACHE_TTL_SECONDS", "30"))

    # Phase 3 External Data & Caching
    OPEN_METEO_BASE_URL: str = os.getenv(
        "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast"
    )
    OVERPASS_API_URL: str = os.getenv(
        "OVERPASS_API_URL", "https://overpass-api.de/api/interpreter"
    )
    API_TIMEOUT_SECONDS: int = int(os.getenv("API_TIMEOUT_SECONDS", "10"))
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "300"))

    # Phase 3 Supabase PostgreSQL
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "").strip()
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "").strip()

    # Optional Phase 7 Gemini integration
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    SESSION_COOKIE_SECURE: bool = _environment in {"production", "prod"}
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    PREFERRED_URL_SCHEME: str = "https" if _environment in {"production", "prod"} else "http"


class DevelopmentConfig(Config):
    """Local development defaults."""

    ENV = "development"
    DEBUG = _parse_bool(os.getenv("FLASK_DEBUG"), default=True)


class ProductionConfig(Config):
    """Production defaults with mandatory secrets and safe cross-origin behavior."""

    ENV = "production"
    DEBUG = False
    SESSION_COOKIE_SECURE = True


def get_config(config_name: str = None) -> Type[Config]:
    """Return a known configuration class without dynamically importing code."""
    name = (config_name or _environment).strip().lower()
    if name in {"production", "prod"}:
        return ProductionConfig
    if name in {"development", "dev", "testing", "test"}:
        return DevelopmentConfig
    raise ValueError("APP_ENV must be development, testing, or production.")
