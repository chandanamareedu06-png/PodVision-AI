"""End-to-end audio processing pipeline executed in background jobs.

Pipeline stages:
1. ``downloading_audio`` — fetches audio from cloud object storage into a temp dir.
2. ``analyzing_audio`` — extracts metadata & optionally normalizes with FFmpeg.
3. ``transcribing`` — calls Whisper-compatible STT provider.
4. ``diarizing`` — runs optional Pyannote speaker diarization (if configured).
5. ``generating_insights`` — generates summaries, topics, chapters, quotes, sentiment.
6. ``completed`` (or ``failed`` with clear error_code and message).

Temporary local files are ALWAYS deleted in the ``finally`` block.
"""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from bson import ObjectId

from app.ai_models.base import (
    AIProviderError,
    DiarizationProvider,
    LLMProvider,
    ProviderNotConfiguredError,
    TranscriptionProvider,
)
from app.ai_models.diarization import align_speakers_to_segments
from app.ai_models.factory import (
    build_diarization_provider,
    build_llm_provider,
    build_transcription_provider,
)
from app.services.config import Member3Config, load_member3_config
from app.services.repository import PodcastContentRepository
from app.services.storage_service import (
    StorageError,
    StorageService,
    build_storage_service,
)
from app.utils.audio import convert_to_wav_mono_16k, extract_audio_metadata


logger = logging.getLogger(__name__)


def process_podcast_pipeline(
    *,
    db: Any,
    podcast_id: ObjectId,
    user_id: ObjectId,
    job_id: str,
    language: str | None = None,
    enable_diarization: bool = True,
    generate_insights: bool = True,
    config: Member3Config | None = None,
    storage_service: StorageService | None = None,
    stt_provider: TranscriptionProvider | None = None,
    diarization_provider: DiarizationProvider | None = None,
    llm_provider: LLMProvider | None = None,
) -> None:
    """Run the full processing pipeline and persist status/results in MongoDB."""
    cfg = config or load_member3_config()
    repo = PodcastContentRepository(db)
    podcast = repo.get_podcast(podcast_id, user_id=user_id)
    if podcast is None:
        logger.warning("Podcast %s not found for job %s", podcast_id, job_id)
        return

    warnings: list[str] = []
    transcription_completed = False

    try:
        repo.update_podcast_status(
            podcast_id,
            status="processing",
            transcription_status="processing",
            stage="downloading_audio",
            progress=10,
            job_id=job_id,
            extra_fields={"ai_warnings": []},
        )

        # Resolve providers early so missing credentials fail clearly and quickly.
        storage = storage_service or build_storage_service(cfg)
        stt = stt_provider or build_transcription_provider(cfg)

        audio_storage = podcast.get("audio_storage") or {}
        object_key = podcast.get("storage_object_key") or audio_storage.get("object_key")
        if not object_key:
            raise StorageError(
                "Podcast record is missing cloud storage object_key.",
                error_code="MISSING_AUDIO_REFERENCE",
            )

        audio_bytes = storage.download_bytes(object_key)

        with tempfile.TemporaryDirectory(prefix="podvision_") as tmp_dir:
            original_name = podcast.get("original_filename") or "episode.mp3"
            ext = Path(original_name).suffix or (
                f".{podcast['file_extension']}" if podcast.get("file_extension") else ".mp3"
            )
            local_audio = os.path.join(tmp_dir, f"input{ext}")
            with open(local_audio, "wb") as f:
                f.write(audio_bytes)

            # Stage 2: Audio metadata + optional normalization
            repo.update_podcast_status(
                podcast_id,
                status="processing",
                stage="analyzing_audio",
                progress=20,
            )
            metadata = extract_audio_metadata(
                local_audio,
                filename=original_name,
                mime_type=podcast.get("mime_type") or audio_storage.get("content_type", ""),
            )
            processing_audio = local_audio
            converted_wav = os.path.join(tmp_dir, "normalized_16k.wav")
            if ext.lower() != ".wav" and convert_to_wav_mono_16k(local_audio, converted_wav):
                processing_audio = converted_wav

            # Stage 3: Transcription (Whisper-compatible)
            repo.update_podcast_status(
                podcast_id,
                status="processing",
                stage="transcribing",
                progress=35,
            )
            transcript = stt.transcribe(
                processing_audio,
                language=language or cfg.stt_language or None,
            )

            duration_seconds = transcript.duration_seconds or metadata.duration_seconds
            segments = transcript.segments

            # Stage 4: Optional speaker diarization (Pyannote)
            diarization_status = "skipped"
            diarization_reason: str | None = "Speaker diarization was not requested."
            if enable_diarization:
                repo.update_podcast_status(
                    podcast_id,
                    status="processing",
                    stage="diarizing",
                    progress=55,
                )
                diarizer = diarization_provider or build_diarization_provider(cfg)
                diar_result = diarizer.diarize(processing_audio)
                diarization_status = diar_result.status
                diarization_reason = diar_result.reason

                if diar_result.status == "completed" and diar_result.turns:
                    segments = align_speakers_to_segments(segments, diar_result.turns)
                elif diar_result.reason:
                    warnings.append(diar_result.reason)

                repo.save_speakers(
                    podcast_id=podcast_id,
                    user_id=user_id,
                    speakers=diar_result.speakers,
                    turns=[t.to_dict() for t in diar_result.turns],
                    status=diar_result.status,
                    provider=diar_result.provider,
                    model=diar_result.model,
                    reason=diar_result.reason,
                )

            segment_dicts = [s.to_dict() for s in segments]
            repo.save_transcript(
                podcast_id=podcast_id,
                user_id=user_id,
                full_text=transcript.full_text,
                segments=segment_dicts,
                language=transcript.language,
                duration_seconds=duration_seconds,
                provider=transcript.provider,
                model=transcript.model,
                diarization_status=diarization_status,
                diarization_reason=diarization_reason,
            )
            transcription_completed = True
            repo.update_podcast_status(
                podcast_id,
                status="processing",
                transcription_status="completed",
                stage="transcript_saved",
                progress=65,
            )

            # Stage 5: Content insights (summaries, topics, chapters, quotes, sentiment)
            if generate_insights and transcript.full_text.strip():
                repo.update_podcast_status(
                    podcast_id,
                    status="processing",
                    stage="generating_insights",
                    progress=75,
                )
                llm = llm_provider or build_llm_provider(cfg)
                if not llm.is_configured():
                    reason = getattr(
                        llm,
                        "reason",
                        "LLM provider is not configured; transcript saved without AI insights.",
                    )
                    warnings.append(reason)
                else:
                    title = podcast.get("title", "")
                    _run_insight_step(
                        warnings,
                        "summary",
                        lambda: repo.save_summary(
                            podcast_id=podcast_id,
                            user_id=user_id,
                            payload=llm.generate_summaries(transcript.full_text, title=title).to_dict(),
                        ),
                    )
                    _run_insight_step(
                        warnings,
                        "topics",
                        lambda: repo.save_topics(
                            podcast_id=podcast_id,
                            user_id=user_id,
                            topics=[t.to_dict() for t in llm.extract_topics(transcript.full_text)],
                            provider=llm.name,
                            model=llm.model,
                        ),
                    )
                    _run_insight_step(
                        warnings,
                        "chapters",
                        lambda: repo.save_chapters(
                            podcast_id=podcast_id,
                            user_id=user_id,
                            chapters=[
                                c.to_dict()
                                for c in llm.extract_chapters(
                                    segments, duration_seconds=duration_seconds
                                )
                            ],
                            provider=llm.name,
                            model=llm.model,
                        ),
                    )
                    _run_insight_step(
                        warnings,
                        "quotes",
                        lambda: repo.save_quotations(
                            podcast_id=podcast_id,
                            user_id=user_id,
                            quotes=[q.to_dict() for q in llm.extract_quotes(segments)],
                            provider=llm.name,
                            model=llm.model,
                        ),
                    )
                    _run_insight_step(
                        warnings,
                        "sentiment",
                        lambda: repo.save_sentiment(
                            podcast_id=podcast_id,
                            user_id=user_id,
                            payload=llm.estimate_sentiment(segments).to_dict(),
                        ),
                    )

        repo.update_podcast_status(
            podcast_id,
            status="completed",
            stage="completed",
            progress=100,
            extra_fields={
                "audio_metadata": metadata.to_dict(),
                "duration_seconds": duration_seconds,
                "diarization_status": diarization_status,
                "diarization_reason": diarization_reason,
                "ai_warnings": warnings,
            },
        )
    except (ProviderNotConfiguredError, StorageError, AIProviderError) as exc:
        logger.warning("Processing failed for podcast %s: %s", podcast_id, exc)
        _safe_mark_failed(
            repo,
            podcast_id,
            error_message=str(exc),
            error_code=getattr(exc, "error_code", "PROCESSING_FAILED"),
            warnings=warnings,
            transcription_status="completed" if transcription_completed else "failed",
        )
    except Exception as exc:
        logger.exception("Unexpected error processing podcast %s", podcast_id)
        _safe_mark_failed(
            repo,
            podcast_id,
            error_message=f"Unexpected processing error: {exc}",
            error_code="PROCESSING_FAILED",
            warnings=warnings,
            transcription_status="completed" if transcription_completed else "failed",
        )


def _safe_mark_failed(
    repo: PodcastContentRepository,
    podcast_id: ObjectId,
    *,
    error_message: str,
    error_code: str,
    warnings: list[str],
    transcription_status: str = "failed",
) -> None:
    try:
        repo.update_podcast_status(
            podcast_id,
            status="failed",
            transcription_status=transcription_status,
            stage="failed",
            progress=0,
            error_message=error_message,
            error_code=error_code,
            extra_fields={"ai_warnings": warnings},
        )
    except Exception:
        logger.exception("Failed to record failure status for podcast %s", podcast_id)


def _run_insight_step(warnings: list[str], label: str, fn: Any) -> None:
    try:
        fn()
    except Exception as exc:
        logger.warning("Insight generation step '%s' failed: %s", label, exc)
        warnings.append(f"{label.capitalize()} generation failed: {exc}")
