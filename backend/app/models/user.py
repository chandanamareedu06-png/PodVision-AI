"""User document schema helpers and safe API serializer."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _format_utc(value: Any) -> str | None:
    """Serialize a datetime object to an ISO-8601 UTC string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def build_user_document(name: str, email: str, password_hash: str) -> dict[str, Any]:
    """Build a new user MongoDB document using UTC timestamps."""
    now = datetime.now(timezone.utc)
    return {
        "name": name.strip(),
        "email": email.strip().lower(),
        "password_hash": password_hash,
        "role": "user",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }


def serialize_user(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert a MongoDB user document into a safe API payload (never exposes hashes)."""
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "email": doc.get("email", ""),
        "role": doc.get("role", "user"),
        "is_active": bool(doc.get("is_active", True)),
        "created_at": _format_utc(doc.get("created_at")),
        "updated_at": _format_utc(doc.get("updated_at")),
    }
