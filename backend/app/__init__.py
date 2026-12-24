"""Flask application factory for PodVision AI."""

from __future__ import annotations

import logging
import re

from flask import Flask
from flask_cors import CORS

from app.config.settings import get_config
from app.database.mongodb import init_mongodb
from app.routes import auth_bp, health_bp, podcasts_bp
from app.utils.responses import register_error_handlers


def _configure_logging(app: Flask) -> None:
    """Configure concise application logging."""
    level = logging.DEBUG if app.config.get("DEBUG") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def _configure_cors(app: Flask) -> None:
    """Configure Flask-CORS for localhost development and Vercel frontend origins."""
    allowed_origins: list = list(app.config.get("CORS_ORIGINS", []))
    origin_regex = app.config.get("CORS_ORIGIN_REGEX")
    if origin_regex:
        allowed_origins.append(re.compile(origin_regex))

    if not allowed_origins:
        allowed_origins = ["http://localhost:5173"]

    CORS(
        app,
        resources={r"/api/*": {"origins": allowed_origins}},
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
        expose_headers=["Content-Type", "Authorization", "Content-Disposition"],
        supports_credentials=False,
    )


def create_app(config_name: str | None = None, init_db: bool = True) -> Flask:
    """Create and configure the PodVision AI Flask application."""
    app = Flask(__name__)

    config_obj = get_config(config_name)
    app.config.from_object(config_obj)
    # Preserve logical key order (`success`, `message`, `data`) in Flask 3 JSON output.
    app.json.sort_keys = False
    # Avoid 308/301 CORS preflight redirects on `/api/podcasts/` vs `/api/podcasts`.
    app.url_map.strict_slashes = False

    _configure_logging(app)
    _configure_cors(app)
    register_error_handlers(app)

    # Register Member 2 core blueprints.
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(podcasts_bp)

    # Register Member 3 audio, content, generation, and downloads blueprints.
    from app.services.registry import register_member3_blueprints

    register_member3_blueprints(app)

    if init_db:
        init_mongodb(app)

    return app
