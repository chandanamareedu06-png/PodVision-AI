"""Standard JSON response helpers matching the PodVision AI API contract."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from flask import Response, jsonify


def serialize_value(value: Any) -> Any:
    """Recursively convert MongoDB/Python objects into JSON-serializable values."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, dict):
        return {str(k): serialize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_value(item) for item in value]
    return value


def success_response(
    message: str,
    data: Any = None,
    status_code: int = 200,
) -> tuple[Response, int]:
    """Return a contract-compliant JSON success response."""
    payload = {
        "success": True,
        "message": message,
        "data": serialize_value(data if data is not None else {}),
    }
    return jsonify(payload), status_code


def error_response(
    message: str,
    error_code: str,
    status_code: int = 400,
    details: Any = None,
) -> tuple[Response, int]:
    """Return a contract-compliant JSON error response."""
    payload: dict[str, Any] = {
        "success": False,
        "message": message,
        "error_code": error_code,
    }
    if details is not None:
        payload["details"] = serialize_value(details)
    return jsonify(payload), status_code


def parse_object_id(raw_id: str, field_name: str = "id") -> ObjectId:
    """Parse and validate a MongoDB ObjectId string."""
    if not raw_id or not ObjectId.is_valid(raw_id):
        raise ValueError(f"Invalid {field_name}: must be a valid 24-character ObjectId.")
    return ObjectId(raw_id)
