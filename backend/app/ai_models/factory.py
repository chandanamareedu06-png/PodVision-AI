"""Factory functions for constructing configured AI providers."""

from __future__ import annotations

from typing import Any

from app.ai_models.base import (
    DiarizationProvider,
    LLMProvider,
    ProviderNotConfiguredError,
    TranscriptionProvider,
)
from app.ai_models.diarization import PyannoteDiarizationProvider
from app.ai_models.llm import (
    HuggingFaceLLMProvider,
    OpenAICompatibleLLMProvider,
    UnconfiguredLLMProvider,
)
from app.ai_models.transcription import (
    FasterWhisperLocalProvider,
    LocalOpenAIWhisperProvider,
    OpenAICompatibleWhisperProvider,
)
from app.services.config import Member3Config, load_member3_config


def build_transcription_provider(
    config: Member3Config | None = None,
) -> TranscriptionProvider:
    """Return the configured Whisper-compatible STT provider.

    Raises ``ProviderNotConfiguredError`` when no provider is configured so
    callers never silently fall back to fake/mock transcripts.
    """
    cfg = config or load_member3_config()
    provider = cfg.stt_provider

    if not provider:
        if cfg.effective_stt_api_key:
            provider = "openai"
        else:
            raise ProviderNotConfiguredError(
                "No speech-to-text provider is configured. Set STT_PROVIDER "
                "(openai, groq, faster_whisper, or local_whisper) and required credentials."
            )

    if provider in {"openai", "groq", "openai_compatible", "whisper_api"}:
        stt = OpenAICompatibleWhisperProvider(
            api_key=cfg.effective_stt_api_key,
            model=cfg.stt_model or ("whisper-large-v3" if provider == "groq" else "whisper-1"),
            base_url=cfg.stt_api_base_url,
            provider_name=provider,
        )
        if not stt.is_configured():
            raise ProviderNotConfiguredError(
                f"Speech-to-text provider '{provider}' is missing STT_API_KEY "
                "(or AI_PROVIDER_API_KEY)."
            )
        return stt

    if provider == "faster_whisper":
        return FasterWhisperLocalProvider(model=cfg.stt_model or "base")

    if provider == "local_whisper":
        return LocalOpenAIWhisperProvider(model=cfg.stt_model or "base")

    raise ProviderNotConfiguredError(
        f"Unsupported STT_PROVIDER '{provider}'. Choose one of: "
        "openai, groq, openai_compatible, faster_whisper, local_whisper."
    )


def build_diarization_provider(
    config: Member3Config | None = None,
) -> DiarizationProvider:
    """Return the optional speaker diarization provider (may report unavailable)."""
    cfg = config or load_member3_config()
    return PyannoteDiarizationProvider(
        enabled=(cfg.diarization_provider == "pyannote"),
        hf_token=cfg.hf_token,
        model=cfg.diarization_model,
    )


def build_llm_provider(config: Member3Config | None = None) -> LLMProvider:
    """Return the configured LLM provider for summaries, insights, captions, and quizzes."""
    cfg = config or load_member3_config()
    provider = cfg.llm_provider

    if not provider:
        return UnconfiguredLLMProvider(
            "No LLM provider is configured. Set LLM_PROVIDER (openai_compatible or huggingface), "
            "LLM_API_KEY (or AI_PROVIDER_API_KEY), and LLM_MODEL."
        )

    if provider in {"openai", "openai_compatible", "groq", "openrouter"}:
        default_base = {
            "groq": "https://api.groq.com/openai/v1",
            "openrouter": "https://openrouter.ai/api/v1",
        }.get(provider, "https://api.openai.com/v1")
        llm = OpenAICompatibleLLMProvider(
            api_key=cfg.effective_llm_api_key,
            model=cfg.llm_model,
            base_url=cfg.llm_api_base_url or default_base,
            timeout_seconds=cfg.llm_timeout_seconds,
            provider_name=provider,
        )
        if not llm.is_configured():
            return UnconfiguredLLMProvider(
                f"LLM provider '{provider}' is missing LLM_API_KEY (or AI_PROVIDER_API_KEY) "
                "or LLM_MODEL."
            )
        return llm

    if provider in {"huggingface", "hf"}:
        llm_hf = HuggingFaceLLMProvider(
            api_key=cfg.effective_llm_api_key or cfg.hf_token,
            model=cfg.llm_model,
            base_url=cfg.llm_api_base_url,
            timeout_seconds=cfg.llm_timeout_seconds,
        )
        if not llm_hf.is_configured():
            return UnconfiguredLLMProvider(
                "Hugging Face LLM provider is missing LLM_API_KEY (or HF_TOKEN) or LLM_MODEL."
            )
        return llm_hf

    return UnconfiguredLLMProvider(
        f"Unsupported LLM_PROVIDER '{provider}'. Choose openai_compatible, openai, groq, "
        "openrouter, or huggingface."
    )


def get_ai_configuration_status(config: Member3Config | None = None) -> dict[str, Any]:
    """Return a non-secret status summary of configured AI and storage providers."""
    cfg = config or load_member3_config()

    stt_ready = False
    stt_error: str | None = None
    try:
        stt = build_transcription_provider(cfg)
        stt_ready = stt.is_configured()
    except ProviderNotConfiguredError as exc:
        stt_error = str(exc)

    diar = build_diarization_provider(cfg)
    diar_ready, diar_reason = diar.is_available()

    llm = build_llm_provider(cfg)
    llm_ready = llm.is_configured()

    return {
        "stt": {
            "provider": cfg.stt_provider or None,
            "model": cfg.stt_model or None,
            "configured": stt_ready,
            "message": stt_error,
        },
        "diarization": {
            "provider": cfg.diarization_provider or None,
            "model": cfg.diarization_model or None,
            "available": diar_ready,
            "message": diar_reason,
        },
        "llm": {
            "provider": cfg.llm_provider or None,
            "model": cfg.llm_model or None,
            "configured": llm_ready,
            "message": None if llm_ready else getattr(llm, "reason", "Not configured"),
        },
        "storage": {
            "provider": cfg.storage_provider or None,
            "configured": bool(cfg.storage_provider),
            "bucket": cfg.storage_bucket or None,
        },
    }
