"""Asset & content generation orchestration service for Member 3.

Every generator works strictly from real podcast data stored in MongoDB, uploads
generated files to configured cloud object storage, and records asset metadata
in ``generated_assets`` (and ``quizzes`` for quizzes).
"""

from __future__ import annotations

from typing import Any

from bson import ObjectId

from app.ai_models.base import LLMProvider, ProviderNotConfiguredError
from app.ai_models.factory import build_llm_provider
from app.services.config import Member3Config, load_member3_config
from app.services.repository import PodcastContentRepository
from app.services.storage_service import (
    StorageService,
    build_object_key,
    build_storage_service,
)
from app.utils.audio import sanitize_filename
from app.utils.file_generation import (
    format_json_bytes,
    format_transcript_srt,
    format_transcript_txt,
    format_transcript_vtt,
    generate_episode_pdf,
    generate_highlight_card_png,
    generate_podcast_poster_png,
    generate_presentation_pptx,
)


class ContentNotReadyError(RuntimeError):
    """Raised when a generation endpoint is called before prerequisite content exists."""

    error_code = "CONTENT_NOT_READY"


class GenerationService:
    """Orchestrates highlight cards, posters, captions, slides, PDFs, and quizzes."""

    def __init__(
        self,
        db: Any,
        *,
        config: Member3Config | None = None,
        storage_service: StorageService | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> None:
        self.repo = PodcastContentRepository(db)
        self.config = config or load_member3_config()
        self._storage_override = storage_service
        self._llm_override = llm_provider

    def _storage(self) -> StorageService:
        return self._storage_override or build_storage_service(self.config)

    def _llm(self) -> LLMProvider:
        llm = self._llm_override or build_llm_provider(self.config)
        if not llm.is_configured():
            raise ProviderNotConfiguredError(
                getattr(
                    llm,
                    "reason",
                    "LLM provider is not configured. Set LLM_PROVIDER, LLM_API_KEY, and LLM_MODEL.",
                )
            )
        return llm

    def _require_podcast(self, podcast_id: ObjectId, user_id: ObjectId) -> dict[str, Any]:
        podcast = self.repo.get_podcast(podcast_id, user_id=user_id)
        if podcast is None:
            raise LookupError("Podcast not found.")
        return podcast

    def _require_transcript(self, podcast_id: ObjectId) -> dict[str, Any]:
        transcript = self.repo.get_transcript(podcast_id)
        if not transcript or not str(transcript.get("full_text", "")).strip():
            raise ContentNotReadyError(
                "Transcript is not available yet. Process the audio before generating this asset."
            )
        return transcript

    def _store_asset(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        asset_type: str,
        filename: str,
        content_type: str,
        data: bytes,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        safe_filename = sanitize_filename(filename)
        object_key = build_object_key("generated", str(user_id), str(podcast_id), safe_filename)
        stored = self._storage().upload_bytes(
            data=data,
            object_key=object_key,
            content_type=content_type,
        )
        return self.repo.save_generated_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type=asset_type,
            filename=safe_filename,
            storage_info=stored.to_dict(),
            metadata=metadata,
        )

    # ── Highlight cards ───────────────────────────────────────────────────

    def generate_highlight_cards(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        quote_texts: list[str] | None = None,
        theme: str = "midnight",
        aspect: str = "square",
        max_cards: int = 3,
    ) -> list[dict[str, Any]]:
        podcast = self._require_podcast(podcast_id, user_id)
        size_map = {
            "square": (1080, 1080),
            "portrait": (1080, 1350),
            "landscape": (1200, 630),
        }
        size = size_map.get(aspect.lower(), (1080, 1080))

        entries: list[dict[str, Any]] = []
        if quote_texts:
            entries = [{"text": q.strip()} for q in quote_texts if str(q).strip()]
        else:
            quotes_doc = self.repo.get_quotations(podcast_id)
            if quotes_doc and quotes_doc.get("quotes"):
                entries = list(quotes_doc["quotes"])

        if not entries:
            raise ContentNotReadyError(
                "No quotes are available for highlight cards. Provide 'quotes' in the request "
                "or process the episode with an LLM provider to extract quotes."
            )

        assets: list[dict[str, Any]] = []
        for idx, entry in enumerate(entries[: max(1, min(max_cards, 10))], start=1):
            quote_str = str(entry.get("text", "")).strip()
            if not quote_str:
                continue
            png_bytes = generate_highlight_card_png(
                quote_text=quote_str,
                episode_title=podcast.get("title", "Podcast"),
                speaker=entry.get("speaker"),
                timestamp_seconds=entry.get("timestamp"),
                theme=theme,
                size=size,
            )
            asset = self._store_asset(
                podcast_id=podcast_id,
                user_id=user_id,
                asset_type="highlight_card",
                filename=f"highlight_card_{idx}.png",
                content_type="image/png",
                data=png_bytes,
                metadata={
                    "quote": quote_str,
                    "speaker": entry.get("speaker"),
                    "timestamp": entry.get("timestamp"),
                    "theme": theme,
                    "aspect": aspect,
                },
            )
            assets.append(asset)
        return assets

    # ── Podcast poster ────────────────────────────────────────────────────

    def generate_poster(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        theme: str = "midnight",
        host_label: str = "",
        aspect: str = "square",
        custom_subtitle: str = "",
    ) -> dict[str, Any]:
        podcast = self._require_podcast(podcast_id, user_id)
        summary_doc = self.repo.get_summary(podcast_id)
        topics_doc = self.repo.get_topics(podcast_id)

        subtitle = custom_subtitle.strip() or (
            str(summary_doc.get("short", "")).strip() if summary_doc else ""
        )
        topic_names = (
            [str(t.get("name", "")) for t in topics_doc.get("topics", []) if t.get("name")]
            if topics_doc
            else []
        )
        size = (1080, 1920) if aspect.lower() == "story" else (1200, 1200)

        png_bytes = generate_podcast_poster_png(
            title=podcast.get("title", "Untitled Podcast"),
            subtitle=subtitle,
            topics=topic_names,
            duration_seconds=podcast.get("duration_seconds"),
            host_label=host_label,
            theme=theme,
            size=size,
        )
        return self._store_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type="poster",
            filename="podcast_poster.png",
            content_type="image/png",
            data=png_bytes,
            metadata={"theme": theme, "aspect": aspect, "topics": topic_names[:4]},
        )

    # ── Social media captions ─────────────────────────────────────────────

    def generate_captions(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        platforms: list[str] | None = None,
        tone: str = "engaging",
    ) -> dict[str, Any]:
        podcast = self._require_podcast(podcast_id, user_id)
        transcript = self._require_transcript(podcast_id)
        llm = self._llm()

        result = llm.generate_social_captions(
            transcript["full_text"],
            title=podcast.get("title", ""),
            platforms=platforms,
            tone=tone,
        )
        captions = result.get("captions", result)
        payload = {
            "podcast_id": str(podcast_id),
            "title": podcast.get("title", ""),
            "tone": tone,
            "platforms": platforms or list(captions.keys()),
            "captions": captions,
            "provider": llm.name,
            "model": llm.model,
        }
        asset = self._store_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type="captions",
            filename="social_captions.json",
            content_type="application/json",
            data=format_json_bytes(payload),
            metadata={"tone": tone, "provider": llm.name, "model": llm.model},
        )
        return {"asset": asset, **payload}

    # ── PowerPoint slides ─────────────────────────────────────────────────

    def generate_slides(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        slide_count: int = 8,
    ) -> dict[str, Any]:
        podcast = self._require_podcast(podcast_id, user_id)
        transcript = self._require_transcript(podcast_id)
        llm = self._llm()

        slides_outline = llm.generate_slide_outline(
            transcript["full_text"],
            title=podcast.get("title", ""),
            slide_count=max(3, min(slide_count, 20)),
        )
        summary_doc = self.repo.get_summary(podcast_id)
        quotes_doc = self.repo.get_quotations(podcast_id)
        chapters_doc = self.repo.get_chapters(podcast_id)

        pptx_bytes = generate_presentation_pptx(
            title=podcast.get("title", "Podcast Presentation"),
            subtitle=str(summary_doc.get("short", "")) if summary_doc else "",
            slides_data=slides_outline,
            quotes=quotes_doc.get("quotes", []) if quotes_doc else None,
            chapters=chapters_doc.get("chapters", []) if chapters_doc else None,
        )
        asset = self._store_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type="slides_pptx",
            filename="podcast_presentation.pptx",
            content_type=(
                "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            ),
            data=pptx_bytes,
            metadata={
                "slide_count": len(slides_outline),
                "provider": llm.name,
                "model": llm.model,
            },
        )
        return {"asset": asset, "slides": slides_outline}

    # ── Quiz generation ───────────────────────────────────────────────────

    def generate_quiz(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        question_count: int = 5,
        difficulty: str = "medium",
    ) -> dict[str, Any]:
        self._require_podcast(podcast_id, user_id)
        transcript = self._require_transcript(podcast_id)
        llm = self._llm()

        items = llm.generate_quiz(
            transcript["full_text"],
            question_count=max(1, min(question_count, 20)),
            difficulty=difficulty,
        )
        question_dicts = [q.to_dict() for q in items]
        asset = self._store_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type="quiz_json",
            filename="podcast_quiz.json",
            content_type="application/json",
            data=format_json_bytes(
                {
                    "podcast_id": str(podcast_id),
                    "difficulty": difficulty,
                    "questions": question_dicts,
                    "provider": llm.name,
                    "model": llm.model,
                }
            ),
            metadata={
                "question_count": len(question_dicts),
                "difficulty": difficulty,
                "provider": llm.name,
                "model": llm.model,
            },
        )
        quiz_doc = self.repo.save_quiz(
            podcast_id=podcast_id,
            user_id=user_id,
            questions=question_dicts,
            difficulty=difficulty,
            provider=llm.name,
            model=llm.model,
            asset_id=asset["_id"],
        )
        return {"quiz": quiz_doc, "asset": asset}

    # ── Export helpers (PDF, SRT, VTT, TXT) ───────────────────────────────

    def export_episode_pdf(
        self, *, podcast_id: ObjectId, user_id: ObjectId
    ) -> dict[str, Any]:
        podcast = self._require_podcast(podcast_id, user_id)
        transcript = self._require_transcript(podcast_id)
        pdf_bytes = generate_episode_pdf(
            title=podcast.get("title", "Podcast Report"),
            metadata=podcast.get("audio_metadata"),
            summary=self.repo.get_summary(podcast_id),
            topics=(self.repo.get_topics(podcast_id) or {}).get("topics"),
            chapters=(self.repo.get_chapters(podcast_id) or {}).get("chapters"),
            quotes=(self.repo.get_quotations(podcast_id) or {}).get("quotes"),
            sentiment=self.repo.get_sentiment(podcast_id),
            transcript_segments=transcript.get("segments"),
        )
        return self._store_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type="report_pdf",
            filename="podcast_report.pdf",
            content_type="application/pdf",
            data=pdf_bytes,
            metadata={"format": "pdf"},
        )

    def export_transcript_file(
        self, *, podcast_id: ObjectId, user_id: ObjectId, fmt: str
    ) -> dict[str, Any]:
        self._require_podcast(podcast_id, user_id)
        transcript = self._require_transcript(podcast_id)
        segments = transcript.get("segments", [])
        fmt_lower = fmt.lower()

        if fmt_lower == "srt":
            content = format_transcript_srt(segments).encode("utf-8")
            ctype = "application/x-subrip"
        elif fmt_lower == "vtt":
            content = format_transcript_vtt(segments).encode("utf-8")
            ctype = "text/vtt"
        elif fmt_lower == "txt":
            content = format_transcript_txt(segments, transcript.get("full_text", "")).encode(
                "utf-8"
            )
            ctype = "text/plain"
        else:
            raise ValueError("Unsupported transcript export format. Use srt, vtt, or txt.")

        return self._store_asset(
            podcast_id=podcast_id,
            user_id=user_id,
            asset_type=f"transcript_{fmt_lower}",
            filename=f"transcript.{fmt_lower}",
            content_type=ctype,
            data=content,
            metadata={"format": fmt_lower},
        )
