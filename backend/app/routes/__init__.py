"""Core Flask route blueprints owned by Member 2."""

from .auth import auth_bp
from .health import health_bp
from .podcasts import podcasts_bp

__all__ = [
    "auth_bp",
    "podcasts_bp",
    "health_bp",
]
