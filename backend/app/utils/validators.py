"""Request body, field, ObjectId, and pagination validation helpers."""

from __future__ import annotations

import re
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from flask import request

from .responses import APIError

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

VALID_PODCAST_STATUSES = {
    "created",
    "uploaded",
    "queued",
    "processing",
    "completed",
    "failed",
}


def get_json_body() -> dict[str, Any]:
    """Parse and validate that the request body is a JSON object."""
    if not request.is_json:
        raise APIError(
            "Request Content-Type must be application/json.",
            "INVALID_CONTENT_TYPE",
            415,
        )
    data = request.get_json(silent=True)
    if data is None or not isinstance(data, dict):
        raise APIError(
            "Request body must be a valid JSON object.",
            "INVALID_JSON_BODY",
            400,
        )
    return data


def validate_required_fields(data: dict[str, Any], fields: list[str]) -> None:
    """Ensure all required fields exist and are non-empty strings when text."""
    missing = []
    for field in fields:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)
    if missing:
        raise APIError(
            f"Missing or empty required field(s): {', '.join(missing)}.",
            "MISSING_FIELDS",
            400,
        )


def validate_name(name: Any) -> str:
    """Validate and normalize a user's display name."""
    if not isinstance(name, str):
        raise APIError("Name must be a string.", "VALIDATION_ERROR", 400)
    cleaned = name.strip()
    if len(cleaned) < 2:
        raise APIError("Name must be at least 2 characters long.", "VALIDATION_ERROR", 400)
    if len(cleaned) > 100:
        raise APIError("Name must not exceed 100 characters.", "VALIDATION_ERROR", 400)
    return cleaned


def validate_email(email: Any) -> str:
    """Validate format and normalize an email address to lowercase."""
    if not isinstance(email, str):
        raise APIError("Email must be a string.", "INVALID_EMAIL", 400)
    cleaned = email.strip().lower()
    if not cleaned or len(cleaned) > 254 or not EMAIL_REGEX.match(cleaned):
        raise APIError("Please provide a valid email address.", "INVALID_EMAIL", 400)
    return cleaned


def validate_password(password: Any) -> str:
    """Enforce reasonable password strength rules."""
    if not isinstance(password, str):
        raise APIError("Password must be a string.", "WEAK_PASSWORD", 400)
    if len(password) < 8:
        raise APIError(
            "Password must be at least 8 characters long.",
            "WEAK_PASSWORD",
            400,
        )
    if len(password) > 128:
        raise APIError(
            "Password must not exceed 128 characters.",
            "WEAK_PASSWORD",
            400,
        )
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise APIError(
            "Password must contain at least one letter and one number.",
            "WEAK_PASSWORD",
            400,
        )
    return password


def parse_object_id(value: str, field_name: str = "id") -> ObjectId:
    """Convert a hex string into a BSON ObjectId or raise a 400 APIError."""
    if not isinstance(value, str) or not ObjectId.is_valid(value):
        raise APIError(
            f"Invalid {field_name}: '{value}' is not a valid ObjectId.",
            "INVALID_OBJECT_ID",
            400,
        )
    try:
        return ObjectId(value)
    except (InvalidId, TypeError) as exc:
        raise APIError(
            f"Invalid {field_name}: '{value}' is not a valid ObjectId.",
            "INVALID_OBJECT_ID",
            400,
        ) from exc


def validate_pagination_params(args) -> tuple[int, int]:
    """Parse and validate `page` and `limit` query parameters."""
    raw_page = args.get("page", "1")
    raw_limit = args.get("limit", "10")

    try:
        page = int(raw_page)
        limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise APIError(
            "Pagination parameters 'page' and 'limit' must be integers.",
            "VALIDATION_ERROR",
            400,
        ) from exc

    if page < 1:
        raise APIError("'page' must be greater than or equal to 1.", "VALIDATION_ERROR", 400)
    if limit < 1 or limit > 100:
        raise APIError("'limit' must be between 1 and 100.", "VALIDATION_ERROR", 400)

    return page, limit


def _validate_tags(tags: Any) -> list[str]:
    """Validate optional list of string tags."""
    if not isinstance(tags, list):
        raise APIError("Tags must be a list of strings.", "VALIDATION_ERROR", 400)
    if len(tags) > 20:
        raise APIError("A maximum of 20 tags is allowed.", "VALIDATION_ERROR", 400)
    cleaned_tags: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            raise APIError("Each tag must be a string.", "VALIDATION_ERROR", 400)
        item = tag.strip()
        if len(item) > 50:
            raise APIError("Each tag must not exceed 50 characters.", "VALIDATION_ERROR", 400)
        if item and item not in cleaned_tags:
            cleaned_tags.append(item)
    return cleaned_tags


def _check_safe_mongo_keys(value: Any) -> None:
    """Reject MongoDB operator (`$`) or dotted (`.`) keys in nested dicts."""
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or key.startswith("$") or "." in key:
                raise APIError(
                    "Metadata keys must not start with '$' or contain '.'.",
                    "VALIDATION_ERROR",
                    400,
                )
            _check_safe_mongo_keys(item)
    elif isinstance(value, list):
        for item in value:
            _check_safe_mongo_keys(item)


def _validate_metadata(metadata: Any) -> dict[str, Any]:
    """Validate optional free-form metadata dictionary."""
    if not isinstance(metadata, dict):
        raise APIError("Metadata must be a JSON object.", "VALIDATION_ERROR", 400)
    _check_safe_mongo_keys(metadata)
    return metadata


def validate_podcast_create(data: dict[str, Any]) -> dict[str, Any]:
    """Validate payload for POST /api/podcasts."""
    validate_required_fields(data, ["title"])

    title = data.get("title")
    if not isinstance(title, str):
        raise APIError("Title must be a string.", "VALIDATION_ERROR", 400)
    title = title.strip()
    if len(title) < 2 or len(title) > 200:
        raise APIError(
            "Title must be between 2 and 200 characters.",
            "VALIDATION_ERROR",
            400,
        )

    description = data.get("description", "")
    if description is None:
        description = ""
    if not isinstance(description, str):
        raise APIError("Description must be a string.", "VALIDATION_ERROR", 400)
    description = description.strip()
    if len(description) > 5000:
        raise APIError(
            "Description must not exceed 5000 characters.",
            "VALIDATION_ERROR",
            400,
        )

    status = data.get("status", "created")
    if not isinstance(status, str) or status.strip().lower() not in VALID_PODCAST_STATUSES:
        raise APIError(
            f"Invalid status. Allowed values: {', '.join(sorted(VALID_PODCAST_STATUSES))}.",
            "VALIDATION_ERROR",
            400,
        )
    status = status.strip().lower()

    metadata = _validate_metadata(data.get("metadata", {}))
    tags = _validate_tags(data.get("tags", []))

    return {
        "title": title,
        "description": description,
        "status": status,
        "metadata": metadata,
        "tags": tags,
    }


def validate_podcast_update(data: dict[str, Any]) -> dict[str, Any]:
    """Validate payload for PUT /api/podcasts/<podcast_id> (permitted fields only)."""
    allowed_fields = {"title", "description", "status", "metadata", "tags"}
    updates: dict[str, Any] = {}

    if "title" in data:
        title = data["title"]
        if not isinstance(title, str):
            raise APIError("Title must be a string.", "VALIDATION_ERROR", 400)
        title = title.strip()
        if len(title) < 2 or len(title) > 200:
            raise APIError(
                "Title must be between 2 and 200 characters.",
                "VALIDATION_ERROR",
                400,
            )
        updates["title"] = title

    if "description" in data:
        description = data["description"]
        if description is None:
            description = ""
        if not isinstance(description, str):
            raise APIError("Description must be a string.", "VALIDATION_ERROR", 400)
        description = description.strip()
        if len(description) > 5000:
            raise APIError(
                "Description must not exceed 5000 characters.",
                "VALIDATION_ERROR",
                400,
            )
        updates["description"] = description

    if "status" in data:
        status = data["status"]
        if not isinstance(status, str) or status.strip().lower() not in VALID_PODCAST_STATUSES:
            raise APIError(
                f"Invalid status. Allowed values: {', '.join(sorted(VALID_PODCAST_STATUSES))}.",
                "VALIDATION_ERROR",
                400,
            )
        updates["status"] = status.strip().lower()

    if "metadata" in data:
        updates["metadata"] = _validate_metadata(data["metadata"])

    if "tags" in data:
        updates["tags"] = _validate_tags(data["tags"])

    # Reject empty update payloads or payloads containing only immutable/unknown keys.
    if not updates:
        raise APIError(
            f"Provide at least one updatable field: {', '.join(sorted(allowed_fields))}.",
            "VALIDATION_ERROR",
            400,
        )

    return updates
