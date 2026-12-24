"""Optional Pyannote speaker diarization provider.

Per the project specification, speaker diarization is optional and must clearly
report when unavailable (missing token, model access, or optional package)
rather than fabricating speaker labels.
"""

from __future__ import annotations

from typing import Any

from app.ai_models.base import (
    DiarizationProvider,
    DiarizationResult,
    DiarizationTurn,
    TranscriptSegment,
)


class PyannoteDiarizationProvider(DiarizationProvider):
    """Speaker diarization backed by ``pyannote.audio`` when configured."""

    name = "pyannote"

    def __init__(
        self,
        *,
        enabled: bool = False,
        hf_token: str = "",
        model: str = "pyannote/speaker-diarization-3.1",
    ) -> None:
        self.enabled = enabled
        self.hf_token = hf_token.strip()
        self.model = model.strip() or "pyannote/speaker-diarization-3.1"
        self._pipeline: Any = None

    def is_available(self) -> tuple[bool, str | None]:
        if not self.enabled:
            return (
                False,
                "Speaker diarization is disabled. Set DIARIZATION_PROVIDER=pyannote and HF_TOKEN to enable it.",
            )
        if not self.hf_token:
            return (
                False,
                "Speaker diarization requires HF_TOKEN with access to the configured Pyannote model.",
            )
        try:
            import pyannote.audio  # noqa: F401
        except ImportError:
            return (
                False,
                "Optional package 'pyannote.audio' is not installed on this server.",
            )
        return True, None

    def diarize(self, audio_path: str) -> DiarizationResult:
        available, reason = self.is_available()
        if not available:
            return DiarizationResult(
                status="unavailable",
                turns=[],
                speakers=[],
                provider=self.name,
                model=self.model,
                reason=reason,
            )

        try:
            from pyannote.audio import Pipeline

            if self._pipeline is None:
                self._pipeline = Pipeline.from_pretrained(
                    self.model, use_auth_token=self.hf_token
                )
            diarization = self._pipeline(audio_path)
            turns: list[DiarizationTurn] = []
            speakers_seen: list[str] = []
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                speaker_label = str(speaker)
                if speaker_label not in speakers_seen:
                    speakers_seen.append(speaker_label)
                turns.append(
                    DiarizationTurn(
                        speaker=speaker_label,
                        start=round(float(turn.start), 3),
                        end=round(float(turn.end), 3),
                    )
                )
            return DiarizationResult(
                status="completed",
                turns=turns,
                speakers=speakers_seen,
                provider=self.name,
                model=self.model,
            )
        except Exception as exc:
            return DiarizationResult(
                status="failed",
                turns=[],
                speakers=[],
                provider=self.name,
                model=self.model,
                reason=f"Pyannote diarization failed: {exc}",
            )


def align_speakers_to_segments(
    segments: list[TranscriptSegment],
    turns: list[DiarizationTurn],
) -> list[TranscriptSegment]:
    """Assign each transcript segment the speaker with the highest time overlap."""
    if not turns:
        return segments

    aligned: list[TranscriptSegment] = []
    for seg in segments:
        best_speaker: str | None = None
        best_overlap = 0.0
        for turn in turns:
            overlap = min(seg.end, turn.end) - max(seg.start, turn.start)
            if overlap > best_overlap:
                best_overlap = overlap
                best_speaker = turn.speaker
        aligned.append(
            TranscriptSegment(
                start=seg.start,
                end=seg.end,
                text=seg.text,
                speaker=best_speaker,
                confidence=seg.confidence,
            )
        )
    return aligned
