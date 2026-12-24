"""Podcast metadata document schema helpers and API serializer."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId


def _format_utc(value: Any) -> str | None:
    """Serialize a datetime object to an ISO-8601 UTC string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def build_podcast_document(
    user_id: ObjectId,
    title: str,
    description: str = "",
    status: str = "created",
    metadata: dict[str, Any] | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Build a new podcast metadata MongoDB document linked to `user_id`."""
    now = datetime.now(timezone.utc)
    return {
        "user_id": user_id,
        "title": title.strip(),
        "description": description.strip(),
        "status": status.strip().lower(),
        "tags": tags if tags is not None else [],
        "metadata": metadata if metadata is not None else {},
        # Populated later by Member 3's audio upload and processing workflows.
        "audio_url": None,
        "audio_filename": None,
        "duration_seconds": None,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
    }


def serialize_podcast(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert a MongoDB podcast document into a JSON-serializable dictionary."""
    return {
        "id": str(doc["_id"]),
        "user_id": str(doc["user_id"]),
        "title": doc.get("title", ""),
        "description": doc.get("description", ""),
        "status": doc.get("status", "created"),
        "tags": doc.get("tags", []),
        "metadata": doc.get("metadata", {}),
        "audio_url": doc.get("audio_url"),
        "audio_filename": doc.get("audio_filename"),
        "duration_seconds": doc.get("duration_seconds"),
        "error_message": doc.get("error_message"),
        "created_at": _format_utc(doc.get("created_at")),
        "updated_at": _format_utc(doc.get("updated_at")),
    }
