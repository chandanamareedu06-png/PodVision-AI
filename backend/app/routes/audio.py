"""Audio upload, background processing, job status, and history routes (Member 3)."""

from __future__ import annotations

import logging
import os
import tempfile
import uuid
from typing import Any

from bson import ObjectId
from flask import Blueprint, request
from pymongo.errors import (
    ConfigurationError,
    ConnectionFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
)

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
logger = logging.getLogger(__name__)


def _get_db_or_error() -> tuple[Any | None, Any | None]:
    """Return ``(db, None)`` or ``(None, json_error_response)`` on DB failure."""
    try:
        return get_mongo_db(), None
    except (ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError, RuntimeError) as exc:
        logger.error("MongoDB unavailable: %s", type(exc).__name__)
        return None, error_response(
            "Database connection is unavailable. Verify MONGO_URI and MongoDB Atlas status.",
            "DATABASE_UNAVAILABLE",
            status_code=503,
        )
    except PyMongoError as exc:
        logger.error("MongoDB error: %s", type(exc).__name__)
        return None, error_response(
            "A database error occurred while connecting to MongoDB.",
            "DATABASE_ERROR",
            status_code=500,
        )


def _rollback_storage(storage: Any, object_key: str) -> None:
    """Best-effort deletion of an uploaded object when MongoDB persistence fails."""
    try:
        storage.delete_object(object_key)
    except Exception:
        logger.warning("Rollback delete failed for object key '%s'.", object_key)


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

    # Confirm both cloud storage and MongoDB are available BEFORE uploading to avoid orphaned files.
    try:
        storage = build_storage_service(cfg)
    except StorageNotConfiguredError as exc:
        return error_response(str(exc), exc.error_code, status_code=503)

    db, db_err = _get_db_or_error()
    if db_err is not None:
        return db_err

    audio_bytes = upload.stream.read()
    if not audio_bytes:
        return error_response(
            "Uploaded audio stream was empty.", "EMPTY_AUDIO_FILE", status_code=400
        )

    podcast_id = ObjectId()
    object_key = build_object_key("audio", str(user_id), str(podcast_id), safe_name)
    stored_filename = object_key.rsplit("/", 1)[-1]

    # Extract lightweight metadata via a short-lived temp file (deleted immediately).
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

    title = ((request.form.get("title") or "").strip() or os.path.splitext(safe_name)[0])[:200]
    ensure_member3_indexes(db)
    repo = PodcastContentRepository(db)

    try:
        doc = repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title=title,
            original_filename=safe_name,
            stored_filename=stored_filename,
            audio_storage=stored.to_dict(),
            audio_metadata=metadata_dict,
        )
    except (ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError) as exc:
        logger.error("MongoDB unavailable during podcast insert: %s", type(exc).__name__)
        _rollback_storage(storage, stored.object_key)
        return error_response(
            "Database connection is unavailable. Audio upload was rolled back.",
            "DATABASE_UNAVAILABLE",
            status_code=503,
        )
    except PyMongoError as exc:
        logger.error("Failed to persist podcast metadata: %s", type(exc).__name__)
        _rollback_storage(storage, stored.object_key)
        return error_response(
            "Failed to save podcast metadata in MongoDB.",
            "DATABASE_ERROR",
            status_code=500,
        )
    except Exception as exc:
        logger.exception("Unexpected error saving podcast metadata")
        _rollback_storage(storage, stored.object_key)
        return error_response(
            f"Failed to save podcast metadata: {exc}", "DATABASE_ERROR", status_code=500
        )

    return success_response(
        "Audio uploaded successfully.",
        {
            "podcast_id": doc["_id"],
            "title": doc["title"],
            "original_filename": doc["original_filename"],
            "stored_filename": doc["stored_filename"],
            "file_extension": doc["file_extension"],
            "mime_type": doc["mime_type"],
            "file_size_bytes": doc["file_size_bytes"],
            "storage_provider": doc["storage_provider"],
            "storage_bucket": doc["storage_bucket"],
            "storage_object_key": doc["storage_object_key"],
            "status": doc["status"],
            "transcription_status": doc["transcription_status"],
            "audio_url": doc["audio_url"],
            "audio_metadata": doc["audio_metadata"],
            "uploaded_at": doc["uploaded_at"],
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

    db, db_err = _get_db_or_error()
    if db_err is not None:
        return db_err

    repo = PodcastContentRepository(db)
    try:
        podcast = repo.get_podcast(podcast_id, user_id=user_id)
    except (ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError) as exc:
        logger.error("MongoDB unavailable fetching podcast: %s", type(exc).__name__)
        return error_response("Database connection is unavailable.", "DATABASE_UNAVAILABLE", 503)
    except PyMongoError as exc:
        logger.error("Failed to fetch podcast for processing: %s", type(exc).__name__)
        return error_response("Failed to retrieve podcast from MongoDB.", "DATABASE_ERROR", 500)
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

    object_key = podcast.get("storage_object_key") or (podcast.get("audio_storage") or {}).get(
        "object_key"
    )
    if not object_key:
        return error_response(
            "Podcast record does not reference an uploaded audio file in cloud storage.",
            "MISSING_AUDIO_REFERENCE",
            status_code=409,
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
    try:
        repo.update_podcast_status(
            podcast_id,
            status="queued",
            transcription_status="pending",
            stage="queued",
            progress=0,
            job_id=job_id,
            extra_fields={
                "error_message": None,
                "error_code": None,
                "ai_warnings": [],
                "started_at": None,
                "completed_at": None,
            },
        )
    except (ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError) as exc:
        logger.error("MongoDB unavailable queueing job: %s", type(exc).__name__)
        return error_response("Database connection is unavailable.", "DATABASE_UNAVAILABLE", 503)
    except PyMongoError as exc:
        logger.error("Failed to queue processing status: %s", type(exc).__name__)
        return error_response("Failed to update processing status in MongoDB.", "DATABASE_ERROR", 500)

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

    db, db_err = _get_db_or_error()
    if db_err is not None:
        return db_err

    repo = PodcastContentRepository(db)
    try:
        podcast = repo.get_podcast(oid, user_id=user_id)
    except (ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError) as exc:
        logger.error("MongoDB unavailable fetching status: %s", type(exc).__name__)
        return error_response("Database connection is unavailable.", "DATABASE_UNAVAILABLE", 503)
    except PyMongoError as exc:
        logger.error("Failed to fetch podcast status: %s", type(exc).__name__)
        return error_response("Failed to read podcast status from MongoDB.", "DATABASE_ERROR", 500)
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
            "transcription_status": podcast.get("transcription_status", "pending"),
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

    db, db_err = _get_db_or_error()
    if db_err is not None:
        return db_err

    repo = PodcastContentRepository(db)
    try:
        docs = repo.list_podcasts_for_user(user_id, limit=limit, skip=skip)
    except (ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError) as exc:
        logger.error("MongoDB unavailable fetching history: %s", type(exc).__name__)
        return error_response("Database connection is unavailable.", "DATABASE_UNAVAILABLE", 503)
    except PyMongoError as exc:
        logger.error("Failed to fetch audio history: %s", type(exc).__name__)
        return error_response("Failed to retrieve audio history from MongoDB.", "DATABASE_ERROR", 500)

    items = [
        {
            "podcast_id": d["_id"],
            "title": d.get("title"),
            "original_filename": d.get("original_filename"),
            "stored_filename": d.get("stored_filename") or d.get("audio_filename"),
            "file_extension": d.get("file_extension") or (d.get("audio_metadata") or {}).get("extension"),
            "mime_type": d.get("mime_type") or (d.get("audio_storage") or {}).get("content_type"),
            "file_size_bytes": d.get("file_size_bytes") or (d.get("audio_metadata") or {}).get("size_bytes"),
            "storage_provider": d.get("storage_provider") or (d.get("audio_storage") or {}).get("provider"),
            "storage_object_key": d.get("storage_object_key") or (d.get("audio_storage") or {}).get("object_key"),
            "status": d.get("status"),
            "transcription_status": d.get("transcription_status", "pending"),
            "stage": d.get("stage"),
            "progress": d.get("progress", 0),
            "duration_seconds": d.get("duration_seconds"),
            "audio_url": d.get("audio_url"),
            "error_message": d.get("error_message"),
            "uploaded_at": d.get("uploaded_at") or d.get("created_at"),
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
