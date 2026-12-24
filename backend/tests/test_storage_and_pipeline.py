"""Tests for cloud storage enforcement and full async processing pipeline."""

from __future__ import annotations

import tempfile
from typing import Any

import pytest
from bson import ObjectId

from app.ai_models.base import (
    ChapterItem,
    DiarizationProvider,
    DiarizationResult,
    DiarizationTurn,
    LLMProvider,
    ProviderNotConfiguredError,
    QuoteItem,
    SentimentEstimate,
    SummaryBundle,
    TopicItem,
    TranscriptSegment,
    TranscriptionProvider,
    TranscriptionResult,
)
from app.services.config import Member3Config
from app.services.generation_service import ContentNotReadyError, GenerationService
from app.services.pipeline_service import process_podcast_pipeline
from app.services.repository import PodcastContentRepository
from app.services.storage_service import (
    LocalDevStorageService,
    StorageNotConfiguredError,
    build_storage_service,
)
from tests.conftest import make_wav_bytes


class _StubSTT(TranscriptionProvider):
    name = "stub_whisper"

    def is_configured(self) -> bool:
        return True

    def transcribe(self, audio_path: str, *, language: str | None = None) -> TranscriptionResult:
        return TranscriptionResult(
            full_text="Welcome to PodVision AI. Today we talk about real audio pipelines.",
            segments=[
                TranscriptSegment(start=0.0, end=2.5, text="Welcome to PodVision AI."),
                TranscriptSegment(
                    start=2.6, end=6.0, text="Today we talk about real audio pipelines."
                ),
            ],
            language="en",
            duration_seconds=6.0,
            provider=self.name,
            model="stub-1",
        )


class _StubDiarizer(DiarizationProvider):
    name = "stub_pyannote"

    def is_available(self) -> tuple[bool, str | None]:
        return True, None

    def diarize(self, audio_path: str) -> DiarizationResult:
        return DiarizationResult(
            status="completed",
            turns=[
                DiarizationTurn(speaker="SPEAKER_00", start=0.0, end=2.6),
                DiarizationTurn(speaker="SPEAKER_01", start=2.6, end=6.0),
            ],
            speakers=["SPEAKER_00", "SPEAKER_01"],
            provider=self.name,
            model="stub-diar",
        )


class _StubLLM(LLMProvider):
    name = "stub_llm"
    model = "stub-model"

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
        if "captions" in system_prompt:
            return {"captions": {"linkedin": {"text": "New episode!", "hashtags": ["#AI"], "cta": "Listen"}}}
        if "slides" in system_prompt:
            return {"slides": [{"title": "Overview", "bullets": ["Point 1"], "speaker_notes": "Note"}]}
        if "questions" in system_prompt:
            return {
                "questions": [
                    {
                        "question": "What is the topic?",
                        "options": ["Audio pipelines", "Cooking", "Sports", "Travel"],
                        "correct_answer_index": 0,
                        "explanation": "Discussed at 00:02.",
                        "difficulty": "easy",
                    }
                ]
            }
        return {}

    def generate_summaries(self, transcript_text: str, title: str = "") -> SummaryBundle:
        return SummaryBundle(
            short="Short summary.",
            medium="Medium summary paragraph.",
            detailed="Detailed summary paragraphs.",
            key_takeaways=["Takeaway 1"],
            provider=self.name,
            model=self.model,
        )

    def extract_topics(self, transcript_text: str) -> list[TopicItem]:
        return [TopicItem(name="Audio Pipelines", description="Processing flow", subtopics=["STT"], relevance_score=0.95)]

    def extract_chapters(self, segments: list[TranscriptSegment], duration_seconds: float | None = None) -> list[ChapterItem]:
        return [ChapterItem(title="Intro", summary="Opening", start=0.0, end=6.0)]

    def extract_quotes(self, segments: list[TranscriptSegment]) -> list[QuoteItem]:
        return [QuoteItem(text="Today we talk about real audio pipelines.", speaker="SPEAKER_01", timestamp=2.6)]

    def estimate_sentiment(self, segments: list[TranscriptSegment]) -> SentimentEstimate:
        return SentimentEstimate(
            overall_label="positive",
            overall_score=0.72,
            distribution={"positive": 0.75, "neutral": 0.2, "negative": 0.05},
            dominant_emotions=["enthusiastic"],
            provider=self.name,
            model=self.model,
        )


def test_storage_refuses_missing_or_local_in_production() -> None:
    prod_missing = Member3Config(flask_env="production", storage_provider="")
    with pytest.raises(StorageNotConfiguredError):
        build_storage_service(prod_missing)

    prod_local = Member3Config(flask_env="production", storage_provider="local")
    with pytest.raises(StorageNotConfiguredError):
        build_storage_service(prod_local)


def test_full_pipeline_and_asset_generation(fake_db: Any) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        storage = LocalDevStorageService(tmp_dir)
        user_id = ObjectId()
        podcast_id = ObjectId()
        wav_bytes = make_wav_bytes(0.4, 16000)
        stored = storage.upload_bytes(
            data=wav_bytes,
            object_key=f"audio/{user_id}/{podcast_id}/ep.wav",
            content_type="audio/wav",
        )

        repo = PodcastContentRepository(fake_db)
        repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title="Real Pipeline Episode",
            original_filename="ep.wav",
            audio_storage=stored.to_dict(),
            audio_metadata={"extension": "wav", "size_bytes": len(wav_bytes)},
        )

        process_podcast_pipeline(
            db=fake_db,
            podcast_id=podcast_id,
            user_id=user_id,
            job_id="job-123",
            config=Member3Config(flask_env="testing"),
            storage_service=storage,
            stt_provider=_StubSTT(),
            diarization_provider=_StubDiarizer(),
            llm_provider=_StubLLM(),
        )

        podcast = repo.get_podcast(podcast_id, user_id)
        assert podcast is not None
        assert podcast["status"] == "completed"
        assert podcast["diarization_status"] == "completed"

        transcript = repo.get_transcript(podcast_id)
        assert transcript is not None
        assert transcript["segments"][0]["speaker"] == "SPEAKER_00"
        assert transcript["segments"][1]["speaker"] == "SPEAKER_01"

        sentiment = repo.get_sentiment(podcast_id)
        assert sentiment is not None
        assert sentiment["is_model_prediction"] is True
        assert "not objective facts" in sentiment["disclaimer"]

        # Test generation service produces real downloadable assets
        gen = GenerationService(
            fake_db,
            config=Member3Config(flask_env="testing"),
            storage_service=storage,
            llm_provider=_StubLLM(),
        )
        cards = gen.generate_highlight_cards(podcast_id=podcast_id, user_id=user_id)
        assert len(cards) == 1
        assert storage.download_bytes(cards[0]["storage"]["object_key"]).startswith(b"\x89PNG")

        poster = gen.generate_poster(podcast_id=podcast_id, user_id=user_id)
        assert storage.download_bytes(poster["storage"]["object_key"]).startswith(b"\x89PNG")

        slides = gen.generate_slides(podcast_id=podcast_id, user_id=user_id, slide_count=4)
        assert slides["asset"]["asset_type"] == "slides_pptx"

        captions = gen.generate_captions(podcast_id=podcast_id, user_id=user_id)
        assert "linkedin" in captions["captions"]

        quiz = gen.generate_quiz(podcast_id=podcast_id, user_id=user_id, question_count=1)
        assert quiz["quiz"]["question_count"] == 1


def test_pipeline_fails_gracefully_when_stt_unconfigured(fake_db: Any) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        storage = LocalDevStorageService(tmp_dir)
        user_id = ObjectId()
        podcast_id = ObjectId()
        stored = storage.upload_bytes(
            data=make_wav_bytes(0.1),
            object_key=f"audio/{user_id}/{podcast_id}/ep.wav",
            content_type="audio/wav",
        )
        repo = PodcastContentRepository(fake_db)
        repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title="Fail Gracefully",
            original_filename="ep.wav",
            audio_storage=stored.to_dict(),
            audio_metadata={"extension": "wav"},
        )

        process_podcast_pipeline(
            db=fake_db,
            podcast_id=podcast_id,
            user_id=user_id,
            job_id="job-fail",
            config=Member3Config(flask_env="testing", stt_provider=""),
            storage_service=storage,
        )

        podcast = repo.get_podcast(podcast_id, user_id)
        assert podcast is not None
        assert podcast["status"] == "failed"
        assert podcast["error_code"] == ProviderNotConfiguredError.error_code


def test_generation_requires_transcript(fake_db: Any) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        storage = LocalDevStorageService(tmp_dir)
        user_id = ObjectId()
        podcast_id = ObjectId()
        repo = PodcastContentRepository(fake_db)
        repo.create_podcast(
            podcast_id=podcast_id,
            user_id=user_id,
            title="Unprocessed",
            original_filename="ep.wav",
            audio_storage={"object_key": "x"},
            audio_metadata={},
        )
        gen = GenerationService(
            fake_db,
            config=Member3Config(flask_env="testing"),
            storage_service=storage,
            llm_provider=_StubLLM(),
        )
        with pytest.raises(ContentNotReadyError):
            gen.generate_quiz(podcast_id=podcast_id, user_id=user_id)
