"""Tests for modular AI provider layer (verifies no fake fallbacks)."""

from __future__ import annotations

import pytest

from app.ai_models.base import (
    DiarizationTurn,
    ProviderNotConfiguredError,
    TranscriptSegment,
    extract_json_object,
)
from app.ai_models.diarization import align_speakers_to_segments
from app.ai_models.factory import (
    build_diarization_provider,
    build_llm_provider,
    build_transcription_provider,
    get_ai_configuration_status,
)
from app.services.config import Member3Config


def test_unconfigured_stt_raises_not_fake_transcript() -> None:
    cfg = Member3Config(stt_provider="", stt_api_key="", ai_provider_api_key="")
    with pytest.raises(ProviderNotConfiguredError):
        build_transcription_provider(cfg)


def test_unconfigured_llm_raises_not_fake_summary() -> None:
    cfg = Member3Config(llm_provider="", llm_api_key="", ai_provider_api_key="")
    llm = build_llm_provider(cfg)
    assert not llm.is_configured()
    with pytest.raises(ProviderNotConfiguredError):
        llm.generate_summaries("Real transcript text here.")


def test_optional_diarization_reports_unavailable_cleanly() -> None:
    cfg = Member3Config(diarization_provider="", hf_token="")
    diar = build_diarization_provider(cfg)
    available, reason = diar.is_available()
    assert not available
    assert reason
    result = diar.diarize("does_not_matter.wav")
    assert result.status == "unavailable"
    assert result.turns == []
    assert result.speakers == []


def test_align_speakers_to_segments() -> None:
    segments = [
        TranscriptSegment(start=0.0, end=4.0, text="Welcome to the show."),
        TranscriptSegment(start=4.5, end=9.0, text="Thanks for having me."),
    ]
    turns = [
        DiarizationTurn(speaker="SPEAKER_00", start=0.0, end=4.2),
        DiarizationTurn(speaker="SPEAKER_01", start=4.3, end=9.5),
    ]
    aligned = align_speakers_to_segments(segments, turns)
    assert aligned[0].speaker == "SPEAKER_00"
    assert aligned[1].speaker == "SPEAKER_01"


def test_extract_json_object_handles_markdown_fences() -> None:
    raw = '```json\n{"short": "Hello", "medium": "World"}\n```'
    parsed = extract_json_object(raw)
    assert parsed["short"] == "Hello"


def test_provider_status_does_not_leak_secrets() -> None:
    cfg = Member3Config(
        stt_provider="openai",
        stt_api_key="sk-super-secret",
        llm_provider="groq",
        llm_api_key="gsk-super-secret",
        llm_model="llama-3.3-70b-versatile",
        storage_provider="r2",
        storage_bucket="podvision-bucket",
        storage_access_key="ak-secret",
        storage_secret_key="sk-secret",
    )
    status = get_ai_configuration_status(cfg)
    serialized = str(status)
    assert "sk-super-secret" not in serialized
    assert "gsk-super-secret" not in serialized
    assert "ak-secret" not in serialized
    assert status["stt"]["configured"] is True
    assert status["llm"]["configured"] is True
    assert status["diarization"]["available"] is False
