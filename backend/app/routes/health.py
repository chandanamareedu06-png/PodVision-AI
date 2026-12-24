"""System health-check route."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify

from app.database.mongodb import test_connection
from app.utils.responses import success_response

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Report server status, live MongoDB connectivity, and API version."""
    db_status = test_connection()
    is_healthy = bool(db_status["connected"])

    payload = {
        "server": "ok",
        "database": db_status["status"],
        "database_connected": is_healthy,
        "database_name": db_status["database_name"],
        "database_message": db_status["message"],
        "api_version": current_app.config.get("API_VERSION", "1.0.0"),
        "environment": current_app.config.get("FLASK_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if is_healthy:
        return success_response(
            data=payload,
            message="PodVision AI API and database are healthy.",
            status_code=200,
        )

    # Return 503 when database is unavailable or unconfigured so monitors alert accurately.
    return (
        jsonify(
            {
                "success": False,
                "message": "Server is running, but database connection is unavailable.",
                "error_code": "DATABASE_UNAVAILABLE",
                "data": payload,
            }
        ),
        503,
    )
