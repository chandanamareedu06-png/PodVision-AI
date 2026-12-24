"""Standardized JSON response helpers and centralized Flask error handlers."""

from __future__ import annotations

import logging
from typing import Any

import jwt
from bson.errors import InvalidId
from flask import Flask, jsonify
from pymongo.errors import (
    ConfigurationError,
    ConnectionFailure,
    DuplicateKeyError,
    PyMongoError,
    ServerSelectionTimeoutError,
)
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Structured exception mapped cleanly to the standard JSON error format."""

    def __init__(
        self,
        message: str,
        error_code: str = "BAD_REQUEST",
        status_code: int = 400,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code


def success_response(
    data: Any = None,
    message: str = "Operation successful",
    status_code: int = 200,
):
    """Build a consistent JSON success response."""
    payload = {
        "success": True,
        "message": message,
        "data": {} if data is None else data,
    }
    return jsonify(payload), status_code


def error_response(
    message: str = "An unexpected error occurred",
    error_code: str = "INTERNAL_SERVER_ERROR",
    status_code: int = 500,
):
    """Build a consistent JSON error response."""
    payload = {
        "success": False,
        "message": message,
        "error_code": error_code,
    }
    return jsonify(payload), status_code


_HTTP_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMIT_EXCEEDED",
    500: "INTERNAL_SERVER_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def register_error_handlers(app: Flask) -> None:
    """Attach centralized JSON error handlers to the Flask application."""

    @app.errorhandler(APIError)
    def handle_api_error(exc: APIError):
        return error_response(exc.message, exc.error_code, exc.status_code)

    @app.errorhandler(InvalidId)
    def handle_invalid_object_id(_exc: InvalidId):
        return error_response("Invalid resource identifier.", "INVALID_OBJECT_ID", 400)

    @app.errorhandler(jwt.ExpiredSignatureError)
    def handle_expired_jwt(_exc: jwt.ExpiredSignatureError):
        return error_response("Authentication token has expired.", "TOKEN_EXPIRED", 401)

    @app.errorhandler(jwt.InvalidTokenError)
    def handle_invalid_jwt(_exc: jwt.InvalidTokenError):
        return error_response("Invalid authentication token.", "INVALID_TOKEN", 401)

    @app.errorhandler(DuplicateKeyError)
    def handle_duplicate_key(exc: DuplicateKeyError):
        logger.warning("MongoDB duplicate key error: %s", exc)
        return error_response("A record with that value already exists.", "DUPLICATE_RESOURCE", 409)

    @app.errorhandler(ServerSelectionTimeoutError)
    @app.errorhandler(ConnectionFailure)
    @app.errorhandler(ConfigurationError)
    def handle_db_unavailable(exc: PyMongoError):
        logger.error("MongoDB connection error: %s", exc)
        return error_response(
            "Database service is currently unavailable. Check MongoDB Atlas configuration.",
            "DATABASE_UNAVAILABLE",
            503,
        )

    @app.errorhandler(PyMongoError)
    def handle_pymongo_error(exc: PyMongoError):
        logger.error("MongoDB operation error: %s", exc)
        return error_response(
            "A database error occurred while processing the request.",
            "DATABASE_ERROR",
            500,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        status_code = exc.code or 500
        code = _HTTP_ERROR_CODES.get(status_code, "HTTP_ERROR")
        message = exc.description or "Request failed."
        return error_response(message, code, status_code)

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return error_response(
            "An internal server error occurred.",
            "INTERNAL_SERVER_ERROR",
            500,
        )
