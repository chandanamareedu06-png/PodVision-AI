"""Audio upload, background processing, job status, and history routes (Member 3)."""

from __future__ import annotations

import os
import tempfile
import uuid
from typing import Any

from bson import ObjectId
from flask import Blueprint, request

from app.ai_models.base import ProviderNotConfiguredError
from app.ai_models.factory import build_transcription_provider, get_ai_configuration_status
from app.services.auth_adapter import get_current_user_oid, require_auth
from app.services.config import load_member3_config
from app.services.db_adapter import get_mongo_db
from app.services.job_service import submit_background_job
from app.services.pipeline_service import process_podcast_pipeline
from app.services.repository import PodcastContentRepository, ensure_member3_indexes
from app.services.responses import error_response, parse_object_id, success_response
from app.services.storage_service import (
    StorageError,
    StorageNotConfiguredError,
    build_object_key,
    build_storage_service,
)
from app.utils.audio import (
    AudioValidationError,
    extract_audio_metadata,
    validate_audio_upload,
)


audio_bp = Blueprint("audio", __name__, url_prefix="/api/audio")


@audio_bp.route("/upload", methods=["POST"])
@require_auth
def upload_audio() -> Any:
    """Validate and upload an audio file to configured cloud object storage."""
    cfg = load_member3_config()
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return error_response(str(exc), "UNAUTHORIZED", status_code=401)

    upload = request.files.get("file") or request.files.get("audio")
    if upload is None:
        return error_response(
            "An audio file is required in multipart field 'file' (or 'audio').",
            "MISSING_FILE",
            status_code=400,
        )

    try:
        safe_name, ext, mime_type, size_bytes = validate_audio_upload(
            filename=upload.filename or "",
            mime_type=upload.mimetype,
            stream=upload.stream,
            max_size_bytes=cfg.max_audio_size_bytes,
            allowed_extensions=cfg.allowed_audio_extensions,
        )
    except AudioValidationError as exc:
        status_code = 413 if exc.error_code == "FILE_TOO_LARGE" else 400
        return error_response(str(exc), exc.error_code, status_code=status_code)

    try:
        storage = build_storage_service(cfg)
    except StorageNotConfiguredError as exc:
        return error_response(str(exc), exc.error_code, status_code=503)

    audio_bytes = upload.stream.read()
    podcast_id = ObjectId()
    object_key = build_object_key("audio", str(user_id), str(podcast_id), safe_name)

    # Extract lightweight metadata via a temporary file that is removed immediately.
    metadata_dict: dict[str, Any] = {
        "filename": safe_name,
        "extension": ext,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
    }
    try:
        with tempfile.TemporaryDirectory(prefix="podvision_meta_") as tmp_dir:
            tmp_path = os.path.join(tmp_dir, f"probe.{ext}")
            with open(tmp_path, "wb") as tmp_file:
                tmp_file.write(audio_bytes)
            metadata_dict = extract_audio_metadata(
                tmp_path, filename=safe_name, mime_type=mime_type
            ).to_dict()
    except Exception:
        pass

    try:
        stored = storage.upload_bytes(
            data=audio_bytes,
            object_key=object_key,
            content_type=mime_type,
        )
    except StorageError as exc:
        return error_response(str(exc), exc.error_code, status_code=502)

    title = (request.form.get("title") or "").strip() or os.path.splitext(safe_name)[0]
    db = get_mongo_db()
    ensure_member3_indexes(db)
    repo = PodcastContentRepository(db)

    try:
        doc = repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title=title,
            original_filename=safe_name,
            audio_storage=stored.to_dict(),
            audio_metadata=metadata_dict,
        )
    except Exception as exc:
        # Clean up uploaded cloud object if DB insert fails.
        try:
            storage.delete_object(object_key)
        except Exception:
            pass
        return error_response(
            f"Failed to save podcast metadata: {exc}", "DATABASE_ERROR", status_code=500
        )

    return success_response(
        "Audio uploaded successfully.",
        {
            "podcast_id": doc["_id"],
            "title": doc["title"],
            "original_filename": doc["original_filename"],
            "status": doc["status"],
            "audio_url": doc["audio_url"],
            "audio_metadata": doc["audio_metadata"],
            "created_at": doc["created_at"],
        },
        status_code=201,
    )


@audio_bp.route("/process", methods=["POST"])
@require_auth
def process_audio() -> Any:
    """Queue asynchronous audio transcription and AI insight generation."""
    cfg = load_member3_config()
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return error_response(str(exc), "UNAUTHORIZED", status_code=401)

    body = request.get_json(silent=True) or {}
    raw_podcast_id = str(body.get("podcast_id") or "").strip()
    try:
        podcast_id = parse_object_id(raw_podcast_id, "podcast_id")
    except ValueError as exc:
        return error_response(str(exc), "VALIDATION_ERROR", status_code=400)

    db = get_mongo_db()
    repo = PodcastContentRepository(db)
    podcast = repo.get_podcast(podcast_id, user_id=user_id)
    if podcast is None:
        return error_response("Podcast not found.", "NOT_FOUND", status_code=404)

    if podcast.get("status") in {"queued", "processing"}:
        return success_response(
            "Audio processing is already in progress.",
            {
                "podcast_id": podcast_id,
                "job_id": podcast.get("job_id"),
                "status": podcast.get("status"),
                "stage": podcast.get("stage"),
                "progress": podcast.get("progress", 0),
            },
            status_code=202,
        )

    # Validate cloud storage and STT provider before queuing so missing credentials
    # return an immediate, actionable 503 configuration error.
    try:
        build_storage_service(cfg)
    except StorageNotConfiguredError as exc:
        return error_response(str(exc), exc.error_code, status_code=503)

    try:
        build_transcription_provider(cfg)
    except ProviderNotConfiguredError as exc:
        return error_response(str(exc), exc.error_code, status_code=503)

    language = body.get("language")
    enable_diarization = bool(body.get("enable_diarization", True))
    generate_insights = bool(body.get("generate_insights", True))

    job_id = uuid.uuid4().hex
    repo.update_podcast_status(
        podcast_id,
        status="queued",
        stage="queued",
        progress=0,
        job_id=job_id,
        extra_fields={"error_message": None, "error_code": None, "ai_warnings": []},
    )

    submit_background_job(
        fn=process_podcast_pipeline,
        kwargs={
            "db": db,
            "podcast_id": podcast_id,
            "user_id": user_id,
            "job_id": job_id,
            "language": str(language).strip() if language else None,
            "enable_diarization": enable_diarization,
            "generate_insights": generate_insights,
            "config": cfg,
        },
        max_workers=cfg.worker_max_threads,
        job_id=job_id,
    )

    return success_response(
        "Audio processing job queued.",
        {
            "podcast_id": podcast_id,
            "job_id": job_id,
            "status": "queued",
            "stage": "queued",
            "progress": 0,
        },
        status_code=202,
    )


@audio_bp.route("/status/<podcast_id>", methods=["GET"])
@require_auth
def get_audio_status(podcast_id: str) -> Any:
    """Return the processing status and available outputs for a podcast."""
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return error_response(str(exc), "UNAUTHORIZED", status_code=401)

    try:
        oid = parse_object_id(podcast_id, "podcast_id")
    except ValueError as exc:
        return error_response(str(exc), "INVALID_ID", status_code=400)

    db = get_mongo_db()
    repo = PodcastContentRepository(db)
    podcast = repo.get_podcast(oid, user_id=user_id)
    if podcast is None:
        return error_response("Podcast not found.", "NOT_FOUND", status_code=404)

    available = {
        "transcript": repo.get_transcript(oid) is not None,
        "summary": repo.get_summary(oid) is not None,
        "topics": repo.get_topics(oid) is not None,
        "chapters": repo.get_chapters(oid) is not None,
        "quotes": repo.get_quotations(oid) is not None,
        "sentiment": repo.get_sentiment(oid) is not None,
        "quiz": repo.get_latest_quiz(oid) is not None,
        "assets_count": len(repo.list_generated_assets(oid)),
    }

    return success_response(
        "Processing status retrieved.",
        {
            "podcast_id": oid,
            "job_id": podcast.get("job_id"),
            "title": podcast.get("title"),
            "status": podcast.get("status"),
            "stage": podcast.get("stage"),
            "progress": podcast.get("progress", 0),
            "duration_seconds": podcast.get("duration_seconds"),
            "diarization_status": podcast.get("diarization_status"),
            "diarization_reason": podcast.get("diarization_reason"),
            "error_message": podcast.get("error_message"),
            "error_code": podcast.get("error_code"),
            "ai_warnings": podcast.get("ai_warnings", []),
            "available_content": available,
            "started_at": podcast.get("started_at"),
            "completed_at": podcast.get("completed_at"),
            "updated_at": podcast.get("updated_at"),
        },
    )


@audio_bp.route("/history", methods=["GET"])
@require_auth
def get_audio_history() -> Any:
    """Return the authenticated user's podcast upload and processing history."""
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return error_response(str(exc), "UNAUTHORIZED", status_code=401)

    try:
        limit = int(request.args.get("limit", 50))
        skip = int(request.args.get("skip", 0))
    except ValueError:
        return error_response(
            "Query parameters 'limit' and 'skip' must be integers.",
            "VALIDATION_ERROR",
            status_code=400,
        )

    db = get_mongo_db()
    repo = PodcastContentRepository(db)
    docs = repo.list_podcasts_for_user(user_id, limit=limit, skip=skip)

    items = [
        {
            "podcast_id": d["_id"],
            "title": d.get("title"),
            "original_filename": d.get("original_filename"),
            "status": d.get("status"),
            "stage": d.get("stage"),
            "progress": d.get("progress", 0),
            "duration_seconds": d.get("duration_seconds"),
            "audio_url": d.get("audio_url"),
            "error_message": d.get("error_message"),
            "created_at": d.get("created_at"),
            "updated_at": d.get("updated_at"),
        }
        for d in docs
    ]

    return success_response(
        "Audio history retrieved.",
        {"items": items, "count": len(items), "limit": limit, "skip": skip},
    )


@audio_bp.route("/providers", methods=["GET"])
@require_auth
def get_provider_status() -> Any:
    """Return non-secret configuration status for AI and storage providers."""
    return success_response(
        "Provider configuration status retrieved.",
        get_ai_configuration_status(load_member3_config()),
    )
