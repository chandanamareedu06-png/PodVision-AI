"""Tests for health check, CORS headers, and centralized error handling."""

from __future__ import annotations

from app.database import mongodb


def test_health_unconfigured_returns_503(app, client):
    """When MongoDB Atlas is not configured, /api/health reports 503 honestly."""
    mongodb._configured = False
    mongodb._mongo_client = None
    mongodb._database = None
    mongodb._last_error = "MONGO_URI is not configured in environment variables."

    res = client.get("/api/health")
    body = res.get_json()

    assert res.status_code == 503
    assert body["success"] is False
    assert body["error_code"] == "DATABASE_UNAVAILABLE"
    assert body["data"]["server"] == "ok"
    assert body["data"]["database"] == "not_configured"
    assert body["data"]["database_connected"] is False
    assert body["data"]["api_version"] == "1.0.0"


def test_health_connected_returns_200(client, monkeypatch):
    """When MongoDB ping succeeds, /api/health returns 200 with metadata."""
    monkeypatch.setattr(
        "app.routes.health.test_connection",
        lambda: {
            "connected": True,
            "status": "connected",
            "database_name": "podvision_ai",
            "message": "MongoDB Atlas connection is healthy.",
        },
    )

    res = client.get("/api/health")
    body = res.get_json()

    assert res.status_code == 200
    assert body["success"] is True
    assert body["data"]["server"] == "ok"
    assert body["data"]["database"] == "connected"
    assert body["data"]["database_connected"] is True


def test_cors_allows_configured_localhost_origin(client):
    """CORS permits requests from localhost Vite frontend."""
    res = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert res.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"


def test_unknown_route_uses_standard_error_envelope(client):
    """404 errors return consistent JSON error structure."""
    res = client.get("/api/does-not-exist")
    body = res.get_json()

    assert res.status_code == 404
    assert body["success"] is False
    assert body["error_code"] == "NOT_FOUND"
    assert "message" in body


def test_production_config_requires_strong_secrets_and_reads_live_env(monkeypatch):
    """ProductionConfig fails fast on missing/placeholder secrets and reads live env vars."""
    import pytest

    from app.config.settings import get_config

    monkeypatch.setenv("SECRET_KEY", "replace_me")
    monkeypatch.setenv("JWT_SECRET_KEY", "replace_me")
    with pytest.raises(ValueError, match="SECRET_KEY"):
        get_config("production")

    monkeypatch.setenv("SECRET_KEY", "strong-secret-key-example-123456")
    monkeypatch.setenv("JWT_SECRET_KEY", "strong-jwt-secret-key-example-123456")
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://podvision.vercel.app")
    cfg = get_config("production")
    assert cfg.DEBUG is False
    assert "https://podvision.vercel.app" in cfg.CORS_ORIGINS
    assert cfg.CORS_ORIGIN_REGEX is not None

