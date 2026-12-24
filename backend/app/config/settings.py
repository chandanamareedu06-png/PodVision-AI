"""Environment-driven Flask configuration for PodVision AI."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load backend/.env if it exists without overriding already-set process env vars.
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

_PLACEHOLDER_SECRETS = {"", "replace_me", "changeme", "your_secret_here"}


def _parse_origins(raw_origins: str | None) -> list[str]:
    """Parse a comma-separated list of CORS origins."""
    if not raw_origins:
        return []
    origins = []
    for item in raw_origins.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    return origins


def _parse_int_env(name: str, default: int, minimum: int = 1) -> int:
    """Safely parse a positive integer environment variable."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer.") from exc
    if value < minimum:
        raise ValueError(f"Environment variable {name} must be >= {minimum}.")
    return value


class BaseConfig:
    """Shared base configuration evaluated freshly from environment variables."""

    APP_NAME: str = "PodVision AI Backend"
    JWT_ALGORITHM: str = "HS256"
    # Request size limit (50 MB; Member 3 may adjust for audio uploads)
    MAX_CONTENT_LENGTH: int = 50 * 1024 * 1024

    DEBUG: bool = False
    TESTING: bool = False

    def __init__(self) -> None:
        self.API_VERSION: str = os.getenv("API_VERSION", "1.0.0").strip() or "1.0.0"
        self.FLASK_ENV: str = os.getenv("FLASK_ENV", "development").strip().lower()

        self.SECRET_KEY: str = os.getenv("SECRET_KEY", "").strip()
        self.JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "").strip()
        self.JWT_ACCESS_TOKEN_EXPIRES_HOURS: int = _parse_int_env(
            "JWT_ACCESS_TOKEN_EXPIRES_HOURS", 24, minimum=1
        )

        # MongoDB Atlas configuration (never hardcode credentials)
        self.MONGO_URI: str = os.getenv("MONGO_URI", "").strip()
        self.DATABASE_NAME: str = (
            os.getenv("DATABASE_NAME", "podvision_ai").strip() or "podvision_ai"
        )
        self.MONGO_SERVER_SELECTION_TIMEOUT_MS: int = _parse_int_env(
            "MONGO_SERVER_SELECTION_TIMEOUT_MS", 5000, minimum=500
        )

        # CORS origins: supports comma-separated URLs in FRONTEND_ORIGIN and optional regex
        self.FRONTEND_ORIGIN: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
        self.CORS_ORIGINS: list[str] = _parse_origins(self.FRONTEND_ORIGIN)
        self.CORS_ORIGIN_REGEX: str | None = (
            os.getenv("CORS_ORIGIN_REGEX", "").strip() or None
        )


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG: bool = True

    def __init__(self) -> None:
        super().__init__()
        self.FLASK_ENV = "development"

        # Ensure local Vite dev origins are permitted in development.
        dev_origins = list(self.CORS_ORIGINS)
        for default_origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            if default_origin not in dev_origins:
                dev_origins.append(default_origin)
        self.CORS_ORIGINS = dev_origins

        if self.SECRET_KEY in _PLACEHOLDER_SECRETS:
            logger.warning(
                "SECRET_KEY is not configured; using an insecure development fallback. "
                "Set SECRET_KEY in backend/.env."
            )
            self.SECRET_KEY = "dev-only-insecure-secret-key-do-not-use-in-prod"

        if self.JWT_SECRET_KEY in _PLACEHOLDER_SECRETS:
            logger.warning(
                "JWT_SECRET_KEY is not configured; using an insecure development fallback. "
                "Set JWT_SECRET_KEY in backend/.env."
            )
            self.JWT_SECRET_KEY = "dev-only-insecure-jwt-secret-key-do-not-use-in-prod"


class ProductionConfig(BaseConfig):
    """Production configuration (Render deployment)."""

    DEBUG: bool = False

    def __init__(self) -> None:
        super().__init__()
        self.FLASK_ENV = "production"

        if self.SECRET_KEY in _PLACEHOLDER_SECRETS:
            raise ValueError("SECRET_KEY must be set to a strong value in production.")
        if self.JWT_SECRET_KEY in _PLACEHOLDER_SECRETS:
            raise ValueError("JWT_SECRET_KEY must be set to a strong value in production.")
        # Allow Vercel preview/production subdomains if no explicit regex is set.
        if not self.CORS_ORIGIN_REGEX:
            self.CORS_ORIGIN_REGEX = r"^https://[a-zA-Z0-9-]+\.vercel\.app$"


class TestingConfig(BaseConfig):
    """Automated testing configuration."""

    TESTING: bool = True
    DEBUG: bool = False

    def __init__(self) -> None:
        super().__init__()
        self.FLASK_ENV = "testing"
        self.SECRET_KEY = "test-secret-key-for-pytest-only"
        self.JWT_SECRET_KEY = "test-jwt-secret-key-for-pytest-only-32bytes"
        self.JWT_ACCESS_TOKEN_EXPIRES_HOURS = 1
        self.CORS_ORIGINS = ["http://localhost:5173"]


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config(config_name: str | None = None) -> BaseConfig:
    """Return an instantiated config object matching FLASK_ENV or config_name."""
    env = (config_name or os.getenv("FLASK_ENV", "development")).strip().lower()
    config_cls = CONFIG_MAP.get(env, DevelopmentConfig)
    return config_cls()
