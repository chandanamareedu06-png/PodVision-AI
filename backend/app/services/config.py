"""Member 3 configuration loader for audio processing, AI providers, and object storage.

Reads settings from Flask ``current_app.config`` first (when inside an app context)
and falls back to environment variables. Does not require modifying Member 2's
``backend/app/config/`` package.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Mapping


def _get_bool(source: Mapping[str, Any], key: str, default: bool = False) -> bool:
    raw = source.get(key)
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _get_int(source: Mapping[str, Any], key: str, default: int) -> int:
    raw = source.get(key)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def _get_str(source: Mapping[str, Any], key: str, default: str = "") -> str:
    raw = source.get(key)
    if raw is None:
        return default
    return str(raw).strip()


def _active_source(config: Mapping[str, Any] | None = None) -> Mapping[str, Any]:
    if config is not None:
        merged = dict(os.environ)
        merged.update({k: v for k, v in config.items() if v is not None})
        return merged
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            merged = dict(os.environ)
            merged.update({k: v for k, v in current_app.config.items() if v is not None})
            return merged
    except ImportError:
        pass
    return os.environ


@dataclass(frozen=True)
class Member3Config:
    """Typed configuration for Member 3 services."""

    # Runtime environment
    flask_env: str = "production"

    # Audio upload constraints
    max_audio_size_mb: int = 100
    allowed_audio_extensions: tuple[str, ...] = (
        "mp3",
        "wav",
        "m4a",
        "aac",
        "ogg",
        "flac",
        "webm",
    )

    # Background processing
    worker_max_threads: int = 2
    processing_timeout_seconds: int = 900

    # Cloud object storage
    storage_provider: str = ""  # s3 | r2 | gcs | cloudinary | local (dev only)
    storage_bucket: str = ""
    storage_region: str = "auto"
    storage_endpoint_url: str = ""
    storage_access_key: str = ""
    storage_secret_key: str = ""
    storage_public_base_url: str = ""
    storage_presign_ttl_seconds: int = 3600
    local_storage_dir: str = ""
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    # Whisper-compatible speech-to-text
    stt_provider: str = ""  # openai | groq | local_whisper | faster_whisper
    stt_api_key: str = ""
    stt_api_base_url: str = ""
    stt_model: str = "whisper-1"
    stt_language: str = ""

    # Optional speaker diarization (Pyannote)
    diarization_provider: str = ""  # pyannote
    hf_token: str = ""
    diarization_model: str = "pyannote/speaker-diarization-3.1"

    # Configurable LLM / Hugging Face content analysis
    llm_provider: str = ""  # openai_compatible | huggingface
    llm_api_key: str = ""
    llm_api_base_url: str = ""
    llm_model: str = ""
    llm_timeout_seconds: int = 120

    # Generic fallback from spec .env.example
    ai_provider_api_key: str = ""

    # Extra provider settings if needed
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def is_production(self) -> bool:
        return self.flask_env.lower() == "production"

    @property
    def max_audio_size_bytes(self) -> int:
        return max(1, self.max_audio_size_mb) * 1024 * 1024

    @property
    def effective_stt_api_key(self) -> str:
        return self.stt_api_key or self.ai_provider_api_key

    @property
    def effective_llm_api_key(self) -> str:
        return self.llm_api_key or self.ai_provider_api_key


def load_member3_config(config: Mapping[str, Any] | None = None) -> Member3Config:
    """Build a ``Member3Config`` from Flask app config and/or environment variables."""
    src = _active_source(config)

    raw_exts = _get_str(src, "ALLOWED_AUDIO_EXTENSIONS", "")
    if raw_exts:
        exts = tuple(e.strip().lower().lstrip(".") for e in raw_exts.split(",") if e.strip())
    else:
        exts = ("mp3", "wav", "m4a", "aac", "ogg", "flac", "webm")

    flask_env = _get_str(src, "FLASK_ENV", _get_str(src, "APP_ENV", "development")).lower()
    if _get_bool(src, "TESTING", False):
        flask_env = "testing"

    return Member3Config(
        flask_env=flask_env,
        max_audio_size_mb=_get_int(src, "MAX_AUDIO_SIZE_MB", 100),
        allowed_audio_extensions=exts,
        worker_max_threads=max(1, _get_int(src, "WORKER_MAX_THREADS", 2)),
        processing_timeout_seconds=max(30, _get_int(src, "PROCESSING_TIMEOUT_SECONDS", 900)),
        storage_provider=_get_str(src, "STORAGE_PROVIDER", "").lower(),
        storage_bucket=_get_str(src, "STORAGE_BUCKET", ""),
        storage_region=_get_str(src, "STORAGE_REGION", "auto"),
        storage_endpoint_url=_get_str(src, "STORAGE_ENDPOINT_URL", ""),
        storage_access_key=_get_str(src, "STORAGE_ACCESS_KEY", ""),
        storage_secret_key=_get_str(src, "STORAGE_SECRET_KEY", ""),
        storage_public_base_url=_get_str(src, "STORAGE_PUBLIC_BASE_URL", ""),
        storage_presign_ttl_seconds=max(60, _get_int(src, "STORAGE_PRESIGN_TTL_SECONDS", 3600)),
        local_storage_dir=_get_str(src, "LOCAL_STORAGE_DIR", ""),
        cloudinary_cloud_name=_get_str(src, "CLOUDINARY_CLOUD_NAME", ""),
        cloudinary_api_key=_get_str(src, "CLOUDINARY_API_KEY", ""),
        cloudinary_api_secret=_get_str(src, "CLOUDINARY_API_SECRET", ""),
        stt_provider=_get_str(src, "STT_PROVIDER", "").lower(),
        stt_api_key=_get_str(src, "STT_API_KEY", ""),
        stt_api_base_url=_get_str(src, "STT_API_BASE_URL", ""),
        stt_model=_get_str(src, "STT_MODEL", "whisper-1"),
        stt_language=_get_str(src, "STT_LANGUAGE", ""),
        diarization_provider=_get_str(src, "DIARIZATION_PROVIDER", "").lower(),
        hf_token=_get_str(src, "HF_TOKEN", _get_str(src, "PYANNOTE_AUTH_TOKEN", "")),
        diarization_model=_get_str(
            src, "DIARIZATION_MODEL", "pyannote/speaker-diarization-3.1"
        ),
        llm_provider=_get_str(src, "LLM_PROVIDER", "").lower(),
        llm_api_key=_get_str(src, "LLM_API_KEY", ""),
        llm_api_base_url=_get_str(src, "LLM_API_BASE_URL", ""),
        llm_model=_get_str(src, "LLM_MODEL", ""),
        llm_timeout_seconds=max(10, _get_int(src, "LLM_TIMEOUT_SECONDS", 120)),
        ai_provider_api_key=_get_str(src, "AI_PROVIDER_API_KEY", ""),
    )
