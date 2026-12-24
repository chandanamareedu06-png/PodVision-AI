"""Export and asset download routes (Member 3).

Endpoint:
- GET /api/download/<asset_id>
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, Response, redirect, request

from app.services.auth_adapter import get_current_user_oid, require_auth
from app.services.config import load_member3_config
from app.services.db_adapter import get_mongo_db
from app.services.repository import PodcastContentRepository
from app.services.responses import error_response, parse_object_id, success_response
from app.services.storage_service import (
    StorageError,
    StorageNotConfiguredError,
    build_storage_service,
)
from app.utils.audio import sanitize_filename


downloads_bp = Blueprint("downloads", __name__, url_prefix="/api")


@downloads_bp.route("/download/<asset_id>", methods=["GET"])
@require_auth
def download_asset(asset_id: str) -> Any:
    """Download a generated asset belonging to the authenticated user."""
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return error_response(str(exc), "UNAUTHORIZED", status_code=401)

    try:
        oid = parse_object_id(asset_id, "asset_id")
    except ValueError as exc:
        return error_response(str(exc), "INVALID_ID", status_code=400)

    repo = PodcastContentRepository(get_mongo_db())
    asset = repo.get_generated_asset(oid, user_id=user_id)
    if asset is None:
        return error_response("Asset not found.", "NOT_FOUND", status_code=404)

    storage_info = asset.get("storage") or {}
    object_key = storage_info.get("object_key")
    if not object_key:
        return error_response(
            "Asset record is missing its storage reference.",
            "ASSET_CORRUPT",
            status_code=500,
        )

    try:
        storage = build_storage_service(load_member3_config())
    except StorageNotConfiguredError as exc:
        return error_response(str(exc), exc.error_code, status_code=503)

    mode = (request.args.get("mode") or "").strip().lower()
    wants_redirect = (request.args.get("redirect") or "").strip().lower() in {"1", "true", "yes"}

    if mode == "url" or wants_redirect:
        signed_url = storage.get_download_url(object_key)
        if signed_url:
            if wants_redirect:
                return redirect(signed_url, code=302)
            return success_response(
                "Signed download URL generated.",
                {
                    "asset_id": oid,
                    "filename": asset.get("filename"),
                    "content_type": asset.get("content_type"),
                    "download_url": signed_url,
                },
            )
        if mode == "url":
            return success_response(
                "Direct streaming download endpoint.",
                {
                    "asset_id": oid,
                    "filename": asset.get("filename"),
                    "content_type": asset.get("content_type"),
                    "download_url": f"/api/download/{oid}",
                },
            )

    try:
        file_bytes = storage.download_bytes(object_key)
    except StorageError as exc:
        return error_response(str(exc), exc.error_code, status_code=502)

    safe_name = sanitize_filename(asset.get("filename") or "asset.bin")
    content_type = asset.get("content_type") or "application/octet-stream"

    return Response(
        file_bytes,
        status=200,
        mimetype=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Content-Length": str(len(file_bytes)),
            "X-Content-Type-Options": "nosniff",
        },
    )
