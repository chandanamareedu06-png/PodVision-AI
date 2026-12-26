"""Podcast content retrieval routes (Member 3).

Endpoints:
- GET /api/transcript/<podcast_id>   (supports optional ?format=srt|vtt|txt)
- GET /api/summary/<podcast_id>
- GET /api/insights/<podcast_id>
- GET /api/chapters/<podcast_id>
- GET /api/quotes/<podcast_id>
- GET /api/sentiment/<podcast_id>
"""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from flask import Blueprint, Response, request

from app.ai_models.base import SENTIMENT_DISCLAIMER
from app.services.auth_adapter import get_current_user_oid, require_auth
from app.services.db_adapter import get_mongo_db
from app.services.repository import PodcastContentRepository
from app.services.responses import error_response, parse_object_id, success_response
from app.utils.audio import sanitize_filename
from app.utils.file_generation import (
    format_transcript_srt,
    format_transcript_txt,
    format_transcript_vtt,
)


content_bp = Blueprint("content", __name__, url_prefix="/api")


def _load_owned_podcast(podcast_id_str: str) -> tuple[ObjectId | None, dict[str, Any] | None, Any]:
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return None, None, error_response(str(exc), "UNAUTHORIZED", status_code=401)

    try:
        oid = parse_object_id(podcast_id_str, "podcast_id")
    except ValueError as exc:
        return None, None, error_response(str(exc), "INVALID_ID", status_code=400)

    repo = PodcastContentRepository(get_mongo_db())
    podcast = repo.get_podcast(oid, user_id=user_id)
    if podcast is None:
        return None, None, error_response("Podcast not found.", "NOT_FOUND", status_code=404)

    return oid, podcast, repo


@content_bp.route("/transcript/<podcast_id>", methods=["GET"])
@require_auth
def get_transcript(podcast_id: str) -> Any:
    """Return the podcast transcript JSON, or export as SRT/VTT/TXT."""
    oid, podcast, repo_or_err = _load_owned_podcast(podcast_id)
    if oid is None or podcast is None:
        return repo_or_err

    repo: PodcastContentRepository = repo_or_err
    doc = repo.get_transcript(oid)
    if doc is None:
        return error_response(
            "Transcript is not available yet for this podcast.",
            "CONTENT_NOT_FOUND",
            status_code=404,
        )

    export_fmt = (request.args.get("format") or "").strip().lower()
    if export_fmt in {"srt", "vtt", "txt"}:
        segments = doc.get("segments", [])
        base_name = sanitize_filename(podcast.get("title") or "transcript").rsplit(".", 1)[0]
        if export_fmt == "srt":
            payload = format_transcript_srt(segments)
            mimetype = "application/x-subrip"
        elif export_fmt == "vtt":
            payload = format_transcript_vtt(segments)
            mimetype = "text/vtt"
        else:
            payload = format_transcript_txt(segments, doc.get("full_text", ""))
            mimetype = "text/plain"

        return Response(
            payload,
            mimetype=mimetype,
            headers={
                "Content-Disposition": f'attachment; filename="{base_name}.{export_fmt}"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    speakers = repo.get_speakers(oid)
    return success_response(
        "Transcript retrieved.",
        {
            "podcast_id": oid,
            "full_text": doc.get("full_text", ""),
            "segments": doc.get("segments", []),
            "word_count": doc.get("word_count", 0),
            "language": doc.get("language"),
            "duration_seconds": doc.get("duration_seconds"),
            "quality": doc.get("quality"),
            "diarization_status": doc.get("diarization_status", "unavailable"),
            "diarization_reason": doc.get("diarization_reason"),
            "speakers": speakers,
            "provider": doc.get("provider"),
            "model": doc.get("model"),
            "updated_at": doc.get("updated_at"),
        },
    )


@content_bp.route("/summary/<podcast_id>", methods=["GET"])
@require_auth
def get_summary(podcast_id: str) -> Any:
    """Return short, medium, and detailed summaries for a podcast."""
    oid, _podcast, repo_or_err = _load_owned_podcast(podcast_id)
    if oid is None:
        return repo_or_err

    repo: PodcastContentRepository = repo_or_err
    doc = repo.get_summary(oid)
    transcript_doc = repo.get_transcript(oid)
    quality = (transcript_doc or {}).get("quality") or (_podcast or {}).get("transcript_quality")
    if doc is None:
        if quality and quality.get("reliable") is False:
            return error_response(
                quality.get("reason")
                or "Transcription appears empty, incomplete, or unreliable. Summary generation was skipped.",
                "TRANSCRIPT_UNRELIABLE",
                status_code=422,
            )
        return error_response(
            "Summary is not available yet for this podcast.",
            "CONTENT_NOT_FOUND",
            status_code=404,
        )

    return success_response(
        "Summary retrieved.",
        {
            "podcast_id": oid,
            "short": doc.get("short", ""),
            "medium": doc.get("medium", ""),
            "detailed": doc.get("detailed", ""),
            "key_takeaways": doc.get("key_takeaways", []),
            "language": (transcript_doc or {}).get("language"),
            "quality": quality,
            "provider": doc.get("provider"),
            "model": doc.get("model"),
            "updated_at": doc.get("updated_at"),
        },
    )


@content_bp.route("/insights/<podcast_id>", methods=["GET"])
@require_auth
def get_insights(podcast_id: str) -> Any:
    """Return aggregated topics, chapters, quotes, speakers, sentiment, and assets."""
    oid, podcast, repo_or_err = _load_owned_podcast(podcast_id)
    if oid is None or podcast is None:
        return repo_or_err

    repo: PodcastContentRepository = repo_or_err
    topics_doc = repo.get_topics(oid)
    chapters_doc = repo.get_chapters(oid)
    quotes_doc = repo.get_quotations(oid)
    sentiment_doc = repo.get_sentiment(oid)
    speakers = repo.get_speakers(oid)
    assets = repo.list_generated_assets(oid)
    latest_quiz = repo.get_latest_quiz(oid)

    sentiment_payload = None
    if sentiment_doc:
        sentiment_payload = {
            **sentiment_doc,
            "is_model_prediction": True,
            "disclaimer": sentiment_doc.get("disclaimer") or SENTIMENT_DISCLAIMER,
        }

    return success_response(
        "Podcast insights retrieved.",
        {
            "podcast_id": oid,
            "title": podcast.get("title"),
            "status": podcast.get("status"),
            "language": podcast.get("language"),
            "transcript_quality": podcast.get("transcript_quality"),
            "ai_warnings": podcast.get("ai_warnings", []),
            "topics": topics_doc.get("topics", []) if topics_doc else [],
            "chapters": chapters_doc.get("chapters", []) if chapters_doc else [],
            "quotes": quotes_doc.get("quotes", []) if quotes_doc else [],
            "speakers": speakers,
            "diarization_status": podcast.get("diarization_status"),
            "diarization_reason": podcast.get("diarization_reason"),
            "sentiment": sentiment_payload,
            "generated_assets": [
                {
                    "asset_id": a["_id"],
                    "asset_type": a.get("asset_type"),
                    "filename": a.get("filename"),
                    "content_type": a.get("content_type"),
                    "size_bytes": a.get("size_bytes"),
                    "download_url": f"/api/download/{a['_id']}",
                    "metadata": a.get("metadata", {}),
                    "created_at": a.get("created_at"),
                }
                for a in assets
            ],
            "quiz": latest_quiz,
        },
    )


@content_bp.route("/chapters/<podcast_id>", methods=["GET"])
@require_auth
def get_chapters(podcast_id: str) -> Any:
    """Return podcast chapters and timestamps."""
    oid, _podcast, repo_or_err = _load_owned_podcast(podcast_id)
    if oid is None:
        return repo_or_err

    repo: PodcastContentRepository = repo_or_err
    doc = repo.get_chapters(oid)
    if doc is None:
        return error_response(
            "Chapters are not available yet for this podcast.",
            "CONTENT_NOT_FOUND",
            status_code=404,
        )

    return success_response(
        "Chapters retrieved.",
        {
            "podcast_id": oid,
            "chapters": doc.get("chapters", []),
            "provider": doc.get("provider"),
            "model": doc.get("model"),
            "updated_at": doc.get("updated_at"),
        },
    )


@content_bp.route("/quotes/<podcast_id>", methods=["GET"])
@require_auth
def get_quotes(podcast_id: str) -> Any:
    """Return extracted notable quotes for a podcast."""
    oid, _podcast, repo_or_err = _load_owned_podcast(podcast_id)
    if oid is None:
        return repo_or_err

    repo: PodcastContentRepository = repo_or_err
    doc = repo.get_quotations(oid)
    if doc is None:
        return error_response(
            "Quotes are not available yet for this podcast.",
            "CONTENT_NOT_FOUND",
            status_code=404,
        )

    return success_response(
        "Quotes retrieved.",
        {
            "podcast_id": oid,
            "quotes": doc.get("quotes", []),
            "provider": doc.get("provider"),
            "model": doc.get("model"),
            "updated_at": doc.get("updated_at"),
        },
    )


@content_bp.route("/sentiment/<podcast_id>", methods=["GET"])
@require_auth
def get_sentiment(podcast_id: str) -> Any:
    """Return sentiment estimates explicitly labelled as model predictions."""
    oid, _podcast, repo_or_err = _load_owned_podcast(podcast_id)
    if oid is None:
        return repo_or_err

    repo: PodcastContentRepository = repo_or_err
    doc = repo.get_sentiment(oid)
    if doc is None:
        return error_response(
            "Sentiment estimate is not available yet for this podcast.",
            "CONTENT_NOT_FOUND",
            status_code=404,
        )

    return success_response(
        "Sentiment estimate retrieved (model prediction).",
        {
            "podcast_id": oid,
            "overall_label": doc.get("overall_label"),
            "overall_score": doc.get("overall_score"),
            "distribution": doc.get("distribution", {}),
            "dominant_emotions": doc.get("dominant_emotions", []),
            "segments": doc.get("segments", []),
            "is_model_prediction": True,
            "disclaimer": doc.get("disclaimer") or SENTIMENT_DISCLAIMER,
            "provider": doc.get("provider"),
            "model": doc.get("model"),
            "updated_at": doc.get("updated_at"),
        },
    )
