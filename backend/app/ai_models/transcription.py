"""Whisper-compatible speech-to-text providers.

Supports:
- ``openai`` / ``groq`` / any OpenAI-compatible ``/audio/transcriptions`` endpoint
- ``faster_whisper`` (optional local model when package is installed)
- ``local_whisper`` (optional ``openai-whisper`` local package)
"""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import Any

from app.ai_models.base import (
    ProviderNotConfiguredError,
    ProviderRequestError,
    TranscriptSegment,
    TranscriptionProvider,
    TranscriptionResult,
)


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), 4)
    except (TypeError, ValueError):
        return None


def _normalize_segments(raw_segments: list[dict[str, Any]] | None) -> list[TranscriptSegment]:
    segments: list[TranscriptSegment] = []
    for item in raw_segments or []:
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        try:
            start = float(item.get("start", 0.0))
        except (TypeError, ValueError):
            start = 0.0
        try:
            end = float(item.get("end", start))
        except (TypeError, ValueError):
            end = start
        segments.append(
            TranscriptSegment(
                start=round(max(0.0, start), 3),
                end=round(max(start, end), 3),
                text=text,
                avg_logprob=_optional_float(item.get("avg_logprob")),
                no_speech_prob=_optional_float(item.get("no_speech_prob")),
                compression_ratio=_optional_float(item.get("compression_ratio")),
            )
        )
    return segments


class OpenAICompatibleWhisperProvider(TranscriptionProvider):
    """Calls any Whisper-compatible HTTP API (OpenAI, Groq, self-hosted Whisper)."""

    DEFAULT_BASE_URLS = {
        "openai": "https://api.openai.com/v1",
        "groq": "https://api.groq.com/openai/v1",
    }

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "whisper-1",
        base_url: str = "",
        provider_name: str = "openai",
        timeout_seconds: int = 300,
    ) -> None:
        self.name = provider_name or "openai"
        self.api_key = api_key.strip()
        self.model = model.strip() or "whisper-1"
        resolved_base = base_url.strip() or self.DEFAULT_BASE_URLS.get(
            self.name, "https://api.openai.com/v1"
        )
        self.base_url = resolved_base.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def transcribe(
        self,
        audio_path: str,
        *,
        language: str | None = None,
    ) -> TranscriptionResult:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                f"Speech-to-text provider '{self.name}' is not configured. "
                "Set STT_PROVIDER, STT_API_KEY (or AI_PROVIDER_API_KEY), and STT_MODEL."
            )

        if not os.path.isfile(audio_path):
            raise ProviderRequestError(f"Audio file not found for transcription: {audio_path}")

        # OpenAI and Groq Whisper APIs enforce a 25 MB maximum upload size per request.
        max_whisper_http_bytes = 25 * 1024 * 1024
        if self.name in {"openai", "groq"} and os.path.getsize(audio_path) > max_whisper_http_bytes:
            size_mb = os.path.getsize(audio_path) / (1024 * 1024)
            raise ProviderRequestError(
                f"Audio file is {size_mb:.1f} MB, which exceeds the 25 MB limit for "
                f"the {self.name} Whisper API. Compress or split the audio below 25 MB.",
                error_code="AUDIO_TOO_LARGE_FOR_STT",
            )

        try:
            import requests
        except ImportError as exc:
            raise ProviderNotConfiguredError(
                "The 'requests' package is required for HTTP Whisper transcription."
            ) from exc

        endpoint = f"{self.base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        mime_type = mimetypes.guess_type(audio_path)[0] or "application/octet-stream"
        filename = Path(audio_path).name

        form_data: dict[str, Any] = {
            "model": self.model,
            "response_format": "verbose_json",
            "timestamp_granularities[]": "segment",
            "temperature": "0",
        }
        normalized_lang = (language or "").strip().lower()
        if normalized_lang and normalized_lang not in {"auto", "detect"}:
            form_data["language"] = normalized_lang

        try:
            with open(audio_path, "rb") as audio_file:
                resp = requests.post(
                    endpoint,
                    headers=headers,
                    data=form_data,
                    files={"file": (filename, audio_file, mime_type)},
                    timeout=self.timeout_seconds,
                )
        except Exception as exc:
            raise ProviderRequestError(
                f"Failed to contact Whisper API ({self.name}): {exc}"
            ) from exc

        if resp.status_code >= 400:
            detail = resp.text[:400]
            raise ProviderRequestError(
                f"Whisper API ({self.name}) returned HTTP {resp.status_code}: {detail}"
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise ProviderRequestError(
                f"Whisper API ({self.name}) returned non-JSON response."
            ) from exc

        full_text = str(payload.get("text", "")).strip()
        segments = _normalize_segments(payload.get("segments"))
        if not segments and full_text:
            duration = payload.get("duration")
            end_ts = float(duration) if duration is not None else 0.0
            segments = [TranscriptSegment(start=0.0, end=round(end_ts, 3), text=full_text)]

        if not full_text:
            full_text = " ".join(s.text for s in segments).strip()

        raw_duration = payload.get("duration")
        duration_val = float(raw_duration) if raw_duration is not None else None

        return TranscriptionResult(
            full_text=full_text,
            segments=segments,
            language=payload.get("language") or language,
            duration_seconds=duration_val,
            provider=self.name,
            model=self.model,
        )


class FasterWhisperLocalProvider(TranscriptionProvider):
    """Optional local speech-to-text using ``faster-whisper``."""

    name = "faster_whisper"

    def __init__(self, *, model: str = "base") -> None:
        self.model = model.strip() or "base"
        self._loaded_model: Any = None

    def is_configured(self) -> bool:
        try:
            import faster_whisper  # noqa: F401

            return True
        except ImportError:
            return False

    def transcribe(
        self,
        audio_path: str,
        *,
        language: str | None = None,
    ) -> TranscriptionResult:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ProviderNotConfiguredError(
                "faster-whisper is not installed. Install it or set STT_PROVIDER=openai/groq."
            ) from exc

        if self._loaded_model is None:
            self._loaded_model = WhisperModel(self.model, device="auto", compute_type="int8")

        try:
            segs_iter, info = self._loaded_model.transcribe(
                audio_path, language=language or None
            )
            segments = [
                TranscriptSegment(
                    start=round(max(0.0, float(s.start)), 3),
                    end=round(max(float(s.start), float(s.end)), 3),
                    text=s.text.strip(),
                )
                for s in segs_iter
                if s.text and s.text.strip()
            ]
        except Exception as exc:
            raise ProviderRequestError(f"faster-whisper transcription failed: {exc}") from exc

        full_text = " ".join(s.text for s in segments).strip()
        duration = getattr(info, "duration", None)
        return TranscriptionResult(
            full_text=full_text,
            segments=segments,
            language=getattr(info, "language", language),
            duration_seconds=float(duration) if duration is not None else None,
            provider=self.name,
            model=self.model,
        )


class LocalOpenAIWhisperProvider(TranscriptionProvider):
    """Optional local speech-to-text using ``openai-whisper``."""

    name = "local_whisper"

    def __init__(self, *, model: str = "base") -> None:
        self.model = model.strip() or "base"
        self._loaded_model: Any = None

    def is_configured(self) -> bool:
        try:
            import whisper  # noqa: F401

            return True
        except ImportError:
            return False

    def transcribe(
        self,
        audio_path: str,
        *,
        language: str | None = None,
    ) -> TranscriptionResult:
        try:
            import whisper
        except ImportError as exc:
            raise ProviderNotConfiguredError(
                "openai-whisper is not installed. Install it or set STT_PROVIDER=openai/groq."
            ) from exc

        if self._loaded_model is None:
            self._loaded_model = whisper.load_model(self.model)

        try:
            kwargs: dict[str, Any] = {}
            if language:
                kwargs["language"] = language
            result = self._loaded_model.transcribe(audio_path, **kwargs)
        except Exception as exc:
            raise ProviderRequestError(f"Local whisper transcription failed: {exc}") from exc

        segments = _normalize_segments(result.get("segments"))
        full_text = str(result.get("text", "")).strip() or " ".join(
            s.text for s in segments
        ).strip()
        duration = segments[-1].end if segments else None
        return TranscriptionResult(
            full_text=full_text,
            segments=segments,
            language=result.get("language") or language,
            duration_seconds=duration,
            provider=self.name,
            model=self.model,
        )
