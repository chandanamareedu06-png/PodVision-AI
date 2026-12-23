"""Helper to register all Member 3 blueprints in Member 2's Flask app factory.

Usage inside Member 2's ``create_app()`` (``backend/app/__init__.py``):

    from app.services.registry import register_member3_blueprints
    register_member3_blueprints(app)
"""

from __future__ import annotations

from flask import Flask


def register_member3_blueprints(app: Flask) -> None:
    """Register audio, content, generation, and download blueprints on ``app``."""
    from app.routes.audio import audio_bp
    from app.routes.content import content_bp
    from app.routes.downloads import downloads_bp
    from app.routes.generation import generation_bp

    app.register_blueprint(audio_bp)
    app.register_blueprint(content_bp)
    app.register_blueprint(generation_bp)
    app.register_blueprint(downloads_bp)
