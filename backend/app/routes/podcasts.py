"""Protected podcast history and metadata CRUD routes."""

from __future__ import annotations

import math
from datetime import datetime, timezone

from flask import Blueprint, g, request
from pymongo import DESCENDING

from app.database.mongodb import PODCASTS_COLLECTION, get_collection
from app.models.podcast import build_podcast_document, serialize_podcast
from app.utils.auth import auth_required
from app.utils.responses import APIError, success_response
from app.utils.validators import (
    VALID_PODCAST_STATUSES,
    get_json_body,
    parse_object_id,
    validate_pagination_params,
    validate_podcast_create,
    validate_podcast_update,
)

podcasts_bp = Blueprint("podcasts", __name__, url_prefix="/api/podcasts")


@podcasts_bp.post("")
@auth_required
def create_podcast():
    """Create a new podcast metadata record associated with the current user."""
    body = get_json_body()
    validated = validate_podcast_create(body)

    podcasts_col = get_collection(PODCASTS_COLLECTION)
    podcast_doc = build_podcast_document(
        user_id=g.current_user_id,
        title=validated["title"],
        description=validated["description"],
        status=validated["status"],
        metadata=validated["metadata"],
        tags=validated["tags"],
    )
    result = podcasts_col.insert_one(podcast_doc)
    podcast_doc["_id"] = result.inserted_id

    return success_response(
        data={"podcast": serialize_podcast(podcast_doc)},
        message="Podcast created successfully.",
        status_code=201,
    )


@podcasts_bp.get("")
@auth_required
def list_podcasts():
    """List only the authenticated user's podcasts, newest first, with pagination."""
    page, limit = validate_pagination_params(request.args)
    query: dict = {"user_id": g.current_user_id}

    status_filter = request.args.get("status")
    if status_filter:
        normalized_status = status_filter.strip().lower()
        if normalized_status not in VALID_PODCAST_STATUSES:
            raise APIError(
                f"Invalid status filter. Allowed values: {', '.join(sorted(VALID_PODCAST_STATUSES))}.",
                "VALIDATION_ERROR",
                400,
            )
        query["status"] = normalized_status

    podcasts_col = get_collection(PODCASTS_COLLECTION)
    total = podcasts_col.count_documents(query)
    skip = (page - 1) * limit

    cursor = (
        podcasts_col.find(query)
        .sort("created_at", DESCENDING)
        .skip(skip)
        .limit(limit)
    )
    podcasts = [serialize_podcast(doc) for doc in cursor]
    total_pages = math.ceil(total / limit) if total > 0 else 0

    return success_response(
        data={
            "podcasts": podcasts,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1,
            },
        },
        message="Podcasts retrieved successfully.",
        status_code=200,
    )


@podcasts_bp.get("/<string:podcast_id>")
@auth_required
def get_podcast(podcast_id: str):
    """Retrieve a single podcast record belonging to the authenticated user."""
    oid = parse_object_id(podcast_id, "podcast_id")
    podcasts_col = get_collection(PODCASTS_COLLECTION)

    # Filtering by both _id and user_id enforces ownership without leaking other users' IDs.
    podcast_doc = podcasts_col.find_one({"_id": oid, "user_id": g.current_user_id})
    if not podcast_doc:
        raise APIError("Podcast not found.", "PODCAST_NOT_FOUND", 404)

    return success_response(
        data={"podcast": serialize_podcast(podcast_doc)},
        message="Podcast retrieved successfully.",
        status_code=200,
    )


@podcasts_bp.put("/<string:podcast_id>")
@auth_required
def update_podcast(podcast_id: str):
    """Update permitted metadata fields of a podcast owned by the current user."""
    oid = parse_object_id(podcast_id, "podcast_id")
    body = get_json_body()
    updates = validate_podcast_update(body)
    updates["updated_at"] = datetime.now(timezone.utc)

    podcasts_col = get_collection(PODCASTS_COLLECTION)
    result = podcasts_col.update_one(
        {"_id": oid, "user_id": g.current_user_id},
        {"$set": updates},
    )
    if result.matched_count == 0:
        raise APIError("Podcast not found.", "PODCAST_NOT_FOUND", 404)

    updated_doc = podcasts_col.find_one({"_id": oid, "user_id": g.current_user_id})
    return success_response(
        data={"podcast": serialize_podcast(updated_doc)},
        message="Podcast updated successfully.",
        status_code=200,
    )


@podcasts_bp.delete("/<string:podcast_id>")
@auth_required
def delete_podcast(podcast_id: str):
    """Delete a podcast metadata record only after verifying user ownership."""
    oid = parse_object_id(podcast_id, "podcast_id")
    podcasts_col = get_collection(PODCASTS_COLLECTION)

    result = podcasts_col.delete_one({"_id": oid, "user_id": g.current_user_id})
    if result.deleted_count == 0:
        raise APIError("Podcast not found.", "PODCAST_NOT_FOUND", 404)

    return success_response(
        data={"deleted_id": str(oid)},
        message="Podcast deleted successfully.",
        status_code=200,
    )
