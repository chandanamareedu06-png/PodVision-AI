"""Tests for transcript quality assessment and anti-hallucination summary guards."""

from __future__ import annotations

import tempfile
from typing import Any

from bson import ObjectId

from app.ai_models.base import (
    LLMProvider,
    SummaryBundle,
    TranscriptSegment,
    TranscriptionProvider,
    TranscriptionResult,
)
from app.services.config import Member3Config
from app.services.pipeline_service import process_podcast_pipeline
from app.services.repository import PodcastContentRepository
from app.services.storage_service import LocalDevStorageService
from app.utils.transcript_quality import assess_transcript_quality
from tests.conftest import make_wav_bytes


class _HallucinatedSTT(TranscriptionProvider):
    name = "stub_whisper"

    def is_configured(self) -> bool:
        return True

    def transcribe(self, audio_path: str, *, language: str | None = None) -> TranscriptionResult:
        return TranscriptionResult(
            full_text="Thank you.",
            segments=[
                TranscriptSegment(
                    start=0.0,
                    end=25.4,
                    text="Thank you.",
                    avg_logprob=-0.63,
                    no_speech_prob=0.04,
                    compression_ratio=0.58,
                )
            ],
            language=language or "English",
            duration_seconds=25.4,
            provider=self.name,
            model="whisper-large-v3",
        )


class _ShortValidSTT(TranscriptionProvider):
    name = "stub_whisper"

    def is_configured(self) -> bool:
        return True

    def transcribe(self, audio_path: str, *, language: str | None = None) -> TranscriptionResult:
        text = "Today we compare renewable solar microgrids with diesel generators for rural clinics."
        return TranscriptionResult(
            full_text=text,
            segments=[
                TranscriptSegment(
                    start=0.0,
                    end=8.0,
                    text=text,
                    avg_logprob=-0.22,
                    no_speech_prob=0.02,
                    compression_ratio=1.1,
                )
            ],
            language="en",
            duration_seconds=8.0,
            provider=self.name,
            model="whisper-large-v3",
        )


class _RecordingLLM(LLMProvider):
    name = "recording_llm"
    model = "stub-model"

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def is_configured(self) -> bool:
        return True

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        return {
            "short": "Comparison of solar microgrids and diesel generators for rural clinics.",
            "medium": "The clip compares renewable solar microgrids against diesel generators in rural clinics.",
            "detailed": "The speaker compares renewable solar microgrids with diesel generators for powering rural clinics.",
            "key_takeaways": ["Solar microgrids are compared with diesel generators for rural clinics."],
        }


def test_detects_empty_transcript() -> None:
    report = assess_transcript_quality(full_text="   ", segments=[], duration_seconds=15.0)
    assert report.status == "empty"
    assert report.reliable is False
    assert report.reason


def test_detects_whisper_thank_you_hallucination() -> None:
    report = assess_transcript_quality(
        full_text="Thank you.",
        segments=[
            {
                "start": 0.0,
                "end": 25.38,
                "text": "Thank you.",
                "avg_logprob": -0.6287,
                "no_speech_prob": 0.0362,
                "compression_ratio": 0.5789,
            }
        ],
        duration_seconds=25.38,
        language="English",
    )
    assert report.status == "unreliable"
    assert report.reliable is False
    assert report.matched_hallucination is True
    assert "Telugu" in (report.reason or "")


def test_detects_repetitive_telugu_loop() -> None:
    report = assess_transcript_quality(
        full_text="మీడ్లు కోర్ములు మీడ్లు మీడ్లు",
        segments=[{"start": 0.0, "end": 25.38, "text": "మీడ్లు కోర్ములు మీడ్లు మీడ్లు"}],
        duration_seconds=25.38,
        language="Telugu",
    )
    assert report.status == "unreliable"
    assert report.reliable is False


def test_allows_real_short_speech_transcript() -> None:
    text = "Today we compare renewable solar microgrids with diesel generators for rural clinics."
    report = assess_transcript_quality(
        full_text=text,
        segments=[{"start": 0.0, "end": 8.0, "text": text, "avg_logprob": -0.2}],
        duration_seconds=8.0,
        language="en",
    )
    assert report.status == "short"
    assert report.reliable is True
    assert report.is_short_audio is True


def test_pipeline_skips_summary_and_clears_stale_on_unreliable_transcript(fake_db: Any) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        storage = LocalDevStorageService(tmp_dir)
        user_id = ObjectId()
        podcast_id = ObjectId()
        wav_bytes = make_wav_bytes(0.3, 16000)
        stored = storage.upload_bytes(
            data=wav_bytes,
            object_key=f"audio/{user_id}/{podcast_id}/clip.wav",
            content_type="audio/wav",
        )
        repo = PodcastContentRepository(fake_db)
        repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title="Unreliable Clip",
            original_filename="clip.wav",
            audio_storage=stored.to_dict(),
            audio_metadata={"extension": "wav", "size_bytes": len(wav_bytes)},
        )
        # Seed a stale misleading summary that must be cleared on re-process.
        repo.save_summary(
            podcast_id=podcast_id,
            user_id=user_id,
            payload=SummaryBundle(
                short="The host says thank you.",
                medium="Old misleading summary.",
                detailed="Old filler.",
            ).to_dict(),
        )

        llm = _RecordingLLM()
        process_podcast_pipeline(
            db=fake_db,
            podcast_id=podcast_id,
            user_id=user_id,
            job_id="job-unreliable",
            config=Member3Config(flask_env="testing"),
            storage_service=storage,
            stt_provider=_HallucinatedSTT(),
            llm_provider=llm,
        )

        assert llm.calls == []
        assert repo.get_summary(podcast_id) is None
        podcast = repo.get_podcast(podcast_id, user_id)
        assert podcast is not None
        assert podcast["transcript_quality"]["reliable"] is False
        assert podcast["ai_warnings"]


def test_pipeline_passes_complete_transcript_and_short_mode_to_llm(fake_db: Any) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        storage = LocalDevStorageService(tmp_dir)
        user_id = ObjectId()
        podcast_id = ObjectId()
        wav_bytes = make_wav_bytes(0.3, 16000)
        stored = storage.upload_bytes(
            data=wav_bytes,
            object_key=f"audio/{user_id}/{podcast_id}/short.wav",
            content_type="audio/wav",
        )
        repo = PodcastContentRepository(fake_db)
        repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title="Microgrids",
            original_filename="short.wav",
            audio_storage=stored.to_dict(),
            audio_metadata={"extension": "wav", "size_bytes": len(wav_bytes)},
        )

        llm = _RecordingLLM()
        process_podcast_pipeline(
            db=fake_db,
            podcast_id=podcast_id,
            user_id=user_id,
            job_id="job-short",
            config=Member3Config(flask_env="testing"),
            storage_service=storage,
            stt_provider=_ShortValidSTT(),
            llm_provider=llm,
        )

        assert len(llm.calls) >= 1
        summary_call = llm.calls[0]
        assert "solar microgrids" in summary_call["user_prompt"]
        assert "SHORT audio transcript" in summary_call["user_prompt"]
        assert "NEVER invent" in summary_call["system_prompt"]
        summary = repo.get_summary(podcast_id)
        assert summary is not None
        assert "solar microgrids" in summary["short"].lower()
