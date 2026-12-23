"""Content and visual asset generation routes (Member 3).

Endpoints:
- POST /api/generate/highlights
- POST /api/generate/poster
- POST /api/generate/captions
- POST /api/generate/slides
- POST /api/generate/quiz
- POST /api/generate/report      (PDF export helper via ReportLab)
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, request

from app.ai_models.base import AIProviderError, ProviderNotConfiguredError
from app.services.auth_adapter import get_current_user_oid, require_auth
from app.services.db_adapter import get_mongo_db
from app.services.generation_service import ContentNotReadyError, GenerationService
from app.services.responses import error_response, parse_object_id, success_response
from app.services.storage_service import StorageError, StorageNotConfiguredError
from app.utils.file_generation import FileGenerationError


generation_bp = Blueprint("generation", __name__, url_prefix="/api/generate")


def _asset_summary(asset: dict[str, Any]) -> dict[str, Any]:
    asset_id = asset["_id"]
    return {
        "asset_id": asset_id,
        "podcast_id": asset.get("podcast_id"),
        "asset_type": asset.get("asset_type"),
        "filename": asset.get("filename"),
        "content_type": asset.get("content_type"),
        "size_bytes": asset.get("size_bytes"),
        "url": asset.get("url"),
        "download_url": f"/api/download/{asset_id}",
        "metadata": asset.get("metadata", {}),
        "created_at": asset.get("created_at"),
    }


def _parse_request_context() -> tuple[Any, Any, dict[str, Any]] | tuple[None, None, Any]:
    try:
        user_id = get_current_user_oid()
    except (PermissionError, ValueError) as exc:
        return None, None, error_response(str(exc), "UNAUTHORIZED", status_code=401)

    body = request.get_json(silent=True) or {}
    try:
        podcast_id = parse_object_id(str(body.get("podcast_id") or "").strip(), "podcast_id")
    except ValueError as exc:
        return None, None, error_response(str(exc), "VALIDATION_ERROR", status_code=400)

    return user_id, podcast_id, body


def _handle_generation_error(exc: Exception) -> Any:
    if isinstance(exc, LookupError):
        return error_response(str(exc), "NOT_FOUND", status_code=404)
    if isinstance(exc, ContentNotReadyError):
        return error_response(str(exc), exc.error_code, status_code=409)
    if isinstance(exc, (ProviderNotConfiguredError, StorageNotConfiguredError)):
        return error_response(str(exc), exc.error_code, status_code=503)
    if isinstance(exc, FileGenerationError):
        code = 503 if exc.error_code == "MISSING_DEPENDENCY" else 500
        return error_response(str(exc), exc.error_code, status_code=code)
    if isinstance(exc, (AIProviderError, StorageError)):
        return error_response(str(exc), exc.error_code, status_code=502)
    return error_response(str(exc), "GENERATION_FAILED", status_code=500)


@generation_bp.route("/highlights", methods=["POST"])
@require_auth
def generate_highlights() -> Any:
    """Generate PNG visual highlight cards from extracted or supplied quotes."""
    user_id, podcast_id, body_or_err = _parse_request_context()
    if user_id is None:
        return body_or_err
    body: dict[str, Any] = body_or_err

    quote_texts = body.get("quotes")
    if quote_texts is not None and not isinstance(quote_texts, list):
        return error_response("'quotes' must be a list of strings.", "VALIDATION_ERROR", 400)

    try:
        max_cards = int(body.get("max_cards", 3))
    except (TypeError, ValueError):
        return error_response("'max_cards' must be an integer.", "VALIDATION_ERROR", 400)

    service = GenerationService(get_mongo_db())
    try:
        assets = service.generate_highlight_cards(
            podcast_id=podcast_id,
            user_id=user_id,
            quote_texts=quote_texts,
            theme=str(body.get("theme") or "midnight").lower(),
            aspect=str(body.get("aspect") or "square").lower(),
            max_cards=max_cards,
        )
    except Exception as exc:
        return _handle_generation_error(exc)

    return success_response(
        "Highlight cards generated successfully.",
        {"assets": [_asset_summary(a) for a in assets], "count": len(assets)},
        status_code=201,
    )


@generation_bp.route("/poster", methods=["POST"])
@require_auth
def generate_poster() -> Any:
    """Generate a podcast cover poster PNG."""
    user_id, podcast_id, body_or_err = _parse_request_context()
    if user_id is None:
        return body_or_err
    body: dict[str, Any] = body_or_err

    service = GenerationService(get_mongo_db())
    try:
        asset = service.generate_poster(
            podcast_id=podcast_id,
            user_id=user_id,
            theme=str(body.get("theme") or "midnight").lower(),
            host_label=str(body.get("host_label") or "").strip(),
            aspect=str(body.get("aspect") or "square").lower(),
            custom_subtitle=str(body.get("subtitle") or "").strip(),
        )
    except Exception as exc:
        return _handle_generation_error(exc)

    return success_response(
        "Podcast poster generated successfully.",
        {"asset": _asset_summary(asset)},
        status_code=201,
    )


@generation_bp.route("/captions", methods=["POST"])
@require_auth
def generate_captions() -> Any:
    """Generate platform-tailored social media captions using the configured LLM."""
    user_id, podcast_id, body_or_err = _parse_request_context()
    if user_id is None:
        return body_or_err
    body: dict[str, Any] = body_or_err

    platforms = body.get("platforms")
    if platforms is not None and not isinstance(platforms, list):
        return error_response("'platforms' must be a list of strings.", "VALIDATION_ERROR", 400)

    service = GenerationService(get_mongo_db())
    try:
        result = service.generate_captions(
            podcast_id=podcast_id,
            user_id=user_id,
            platforms=[str(p).strip().lower() for p in platforms] if platforms else None,
            tone=str(body.get("tone") or "engaging").strip(),
        )
    except Exception as exc:
        return _handle_generation_error(exc)

    asset = result.pop("asset")
    return success_response(
        "Social captions generated successfully.",
        {**result, "asset": _asset_summary(asset)},
        status_code=201,
    )


@generation_bp.route("/slides", methods=["POST"])
@require_auth
def generate_slides() -> Any:
    """Generate a PowerPoint presentation (.pptx) from the episode transcript."""
    user_id, podcast_id, body_or_err = _parse_request_context()
    if user_id is None:
        return body_or_err
    body: dict[str, Any] = body_or_err

    try:
        slide_count = int(body.get("slide_count", 8))
    except (TypeError, ValueError):
        return error_response("'slide_count' must be an integer.", "VALIDATION_ERROR", 400)

    service = GenerationService(get_mongo_db())
    try:
        result = service.generate_slides(
            podcast_id=podcast_id,
            user_id=user_id,
            slide_count=slide_count,
        )
    except Exception as exc:
        return _handle_generation_error(exc)

    return success_response(
        "Presentation generated successfully.",
        {"asset": _asset_summary(result["asset"]), "slides": result["slides"]},
        status_code=201,
    )


@generation_bp.route("/quiz", methods=["POST"])
@require_auth
def generate_quiz() -> Any:
    """Generate a comprehension quiz from the episode transcript."""
    user_id, podcast_id, body_or_err = _parse_request_context()
    if user_id is None:
        return body_or_err
    body: dict[str, Any] = body_or_err

    try:
        question_count = int(body.get("question_count", 5))
    except (TypeError, ValueError):
        return error_response("'question_count' must be an integer.", "VALIDATION_ERROR", 400)

    difficulty = str(body.get("difficulty") or "medium").strip().lower()
    if difficulty not in {"easy", "medium", "hard"}:
        return error_response(
            "'difficulty' must be one of: easy, medium, hard.", "VALIDATION_ERROR", 400
        )

    service = GenerationService(get_mongo_db())
    try:
        result = service.generate_quiz(
            podcast_id=podcast_id,
            user_id=user_id,
            question_count=question_count,
            difficulty=difficulty,
        )
    except Exception as exc:
        return _handle_generation_error(exc)

    quiz_doc = result["quiz"]
    return success_response(
        "Quiz generated successfully.",
        {
            "quiz_id": quiz_doc["_id"],
            "podcast_id": podcast_id,
            "difficulty": quiz_doc["difficulty"],
            "question_count": quiz_doc["question_count"],
            "questions": quiz_doc["questions"],
            "asset": _asset_summary(result["asset"]),
        },
        status_code=201,
    )


@generation_bp.route("/report", methods=["POST"])
@require_auth
def generate_pdf_report() -> Any:
    """Generate a downloadable PDF episode report using ReportLab."""
    user_id, podcast_id, body_or_err = _parse_request_context()
    if user_id is None:
        return body_or_err

    service = GenerationService(get_mongo_db())
    try:
        asset = service.export_episode_pdf(podcast_id=podcast_id, user_id=user_id)
    except Exception as exc:
        return _handle_generation_error(exc)

    return success_response(
        "PDF report generated successfully.",
        {"asset": _asset_summary(asset)},
        status_code=201,
    )
