"""Deterministic transcript quality and reliability checks.

Detects empty, incomplete, music-hallucinated, repetitive, or low-confidence
Whisper transcripts BEFORE sending them to an LLM for summarization so the app
never produces misleading summaries like "The host says thank you."
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

# Common Whisper hallucinations emitted on silence, background music, or BGM-heavy clips.
_HALLUCINATION_PHRASES = {
    "thank you",
    "thank you very much",
    "thanks for watching",
    "thank you for watching",
    "thanks for listening",
    "thank you for listening",
    "please subscribe",
    "like and subscribe",
    "subtitles by",
    "amara org",
    "music",
    "applause",
    "laughter",
    "silence",
    "you",
    "bye",
    "bye bye",
    "see you next time",
    "okay",
    "ok",
}


@dataclass
class TranscriptQualityReport:
    status: str  # "good" | "short" | "empty" | "unreliable"
    reliable: bool
    is_short_audio: bool
    word_count: int
    unique_word_ratio: float
    words_per_minute: float | None
    duration_seconds: float | None
    avg_logprob: float | None
    no_speech_prob: float | None
    max_compression_ratio: float | None
    matched_hallucination: bool = False
    reason: str | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_for_phrase_check(text: str) -> str:
    cleaned = re.sub(r"[\[\(\{].*?[\]\)\}]", " ", text)
    cleaned = re.sub(r"[^\w\s]", " ", cleaned, flags=re.UNICODE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned


def _tokenize_words(text: str) -> list[str]:
    return [tok for tok in re.split(r"[\s,.;:!?\"'()\[\]{}\-—–/]+", text.strip()) if tok]


def _extract_segment_metrics(
    segments: list[Any],
) -> tuple[float | None, float | None, float | None]:
    logprobs: list[float] = []
    no_speech_probs: list[float] = []
    compression_ratios: list[float] = []

    for seg in segments or []:
        if isinstance(seg, dict):
            lp = seg.get("avg_logprob")
            nsp = seg.get("no_speech_prob")
            cr = seg.get("compression_ratio")
        else:
            lp = getattr(seg, "avg_logprob", None)
            nsp = getattr(seg, "no_speech_prob", None)
            cr = getattr(seg, "compression_ratio", None)

        if lp is not None:
            try:
                logprobs.append(float(lp))
            except (TypeError, ValueError):
                pass
        if nsp is not None:
            try:
                no_speech_probs.append(float(nsp))
            except (TypeError, ValueError):
                pass
        if cr is not None:
            try:
                compression_ratios.append(float(cr))
            except (TypeError, ValueError):
                pass

    avg_lp = round(sum(logprobs) / len(logprobs), 4) if logprobs else None
    avg_nsp = (
        round(sum(no_speech_probs) / len(no_speech_probs), 4) if no_speech_probs else None
    )
    max_cr = round(max(compression_ratios), 4) if compression_ratios else None
    return avg_lp, avg_nsp, max_cr


def assess_transcript_quality(
    *,
    full_text: str,
    segments: list[Any] | None = None,
    duration_seconds: float | None = None,
    language: str | None = None,
) -> TranscriptQualityReport:
    """Assess whether a Whisper transcript is reliable enough to summarize."""
    text = (full_text or "").strip()
    tokens = _tokenize_words(text)
    word_count = len(tokens)
    lower_tokens = [t.lower() for t in tokens]
    unique_word_ratio = round(len(set(lower_tokens)) / word_count, 4) if word_count else 0.0

    dur: float | None = None
    if duration_seconds is not None:
        try:
            d = float(duration_seconds)
            if d > 0:
                dur = round(d, 3)
        except (TypeError, ValueError):
            dur = None

    wpm = round((word_count / dur) * 60.0, 1) if dur and dur > 0 else None
    avg_lp, avg_nsp, max_cr = _extract_segment_metrics(segments or [])
    is_short_audio = bool((dur is not None and dur <= 20.0) or word_count < 80)

    if not text or word_count == 0:
        msg = (
            "No speech text was detected in the uploaded audio. Check that the file "
            "contains clear spoken dialogue (not silence or music only)."
        )
        return TranscriptQualityReport(
            status="empty",
            reliable=False,
            is_short_audio=True,
            word_count=0,
            unique_word_ratio=0.0,
            words_per_minute=0.0 if dur else None,
            duration_seconds=dur,
            avg_logprob=avg_lp,
            no_speech_prob=avg_nsp,
            max_compression_ratio=max_cr,
            matched_hallucination=False,
            reason=msg,
            warnings=[msg],
        )

    warnings: list[str] = []
    reasons: list[str] = []
    normalized = _normalize_for_phrase_check(text)

    # 1. Whole-transcript Whisper hallucination check (e.g. "Thank you.", "music").
    matched_hallucination = normalized in _HALLUCINATION_PHRASES or (
        word_count <= 4
        and any(normalized == phrase for phrase in _HALLUCINATION_PHRASES)
    )
    if matched_hallucination and ((dur is None) or dur >= 6.0 or (avg_lp is not None and avg_lp < -0.5)):
        reasons.append(
            f"Whisper returned only '{text}', which is a common hallucination on music, "
            "background noise, or unclear/non-English audio."
        )

    # 2. Severely low speech density relative to audio duration.
    if dur is not None and dur >= 15.0 and wpm is not None and wpm < 15.0:
        reasons.append(
            f"Only {word_count} word(s) were transcribed for {dur:.1f}s of audio "
            f"({wpm:.1f} words/min), indicating incomplete or unreliable speech recognition."
        )
    elif dur is not None and dur >= 8.0 and word_count < 4:
        reasons.append(
            f"Only {word_count} word(s) were detected across {dur:.1f}s of audio."
        )

    # 3. Repetitive looping output (e.g. hallucinated Telugu/noise loops).
    if word_count >= 4 and unique_word_ratio <= 0.55 and word_count <= 20:
        reasons.append(
            "The transcript contains heavily repeated words, which typically indicates "
            "a speech-recognition loop caused by background music, noise, or wrong language detection."
        )
    elif word_count >= 20 and unique_word_ratio <= 0.25:
        reasons.append(
            "The transcript is unusually repetitive and may be unreliable for summarization."
        )

    # 4. Whisper acoustic/confidence metrics.
    if max_cr is not None and max_cr > 2.4:
        reasons.append(
            f"High Whisper compression ratio ({max_cr:.2f}) indicates repetitive or corrupted transcription."
        )
    if avg_lp is not None and avg_lp < -1.0:
        reasons.append(
            f"Low transcription confidence (avg_logprob={avg_lp:.2f})."
        )
    if avg_nsp is not None and avg_nsp > 0.8 and word_count < 15:
        reasons.append(
            "Audio appears to contain mostly silence or non-speech sound."
        )

    if reasons:
        lang_hint = (
            f" Detected language was '{language}'."
            if language
            else ""
        )
        guidance = (
            "If this audio is in Telugu, Hindi, Tamil, or another non-English language, "
            "re-upload and select the spoken language explicitly. Summary generation was "
            "skipped to avoid inventing misleading content."
        )
        combined = " ".join(reasons) + lang_hint + " " + guidance
        warnings.append(combined.strip())
        return TranscriptQualityReport(
            status="unreliable",
            reliable=False,
            is_short_audio=is_short_audio,
            word_count=word_count,
            unique_word_ratio=unique_word_ratio,
            words_per_minute=wpm,
            duration_seconds=dur,
            avg_logprob=avg_lp,
            no_speech_prob=avg_nsp,
            max_compression_ratio=max_cr,
            matched_hallucination=matched_hallucination,
            reason=combined.strip(),
            warnings=warnings,
        )

    # 5. Reliable, possibly short transcript.
    if word_count < 15 and (dur is not None and dur < 15.0):
        warnings.append(
            "This is a very short audio clip; the summary will be kept brief and strictly "
            "limited to the words actually spoken."
        )
    if avg_lp is not None and avg_lp < -0.7:
        warnings.append(
            f"Moderate transcription confidence (avg_logprob={avg_lp:.2f}); review the "
            "transcript carefully for recognition mistakes."
        )

    return TranscriptQualityReport(
        status="short" if is_short_audio else "good",
        reliable=True,
        is_short_audio=is_short_audio,
        word_count=word_count,
        unique_word_ratio=unique_word_ratio,
        words_per_minute=wpm,
        duration_seconds=dur,
        avg_logprob=avg_lp,
        no_speech_prob=avg_nsp,
        max_compression_ratio=max_cr,
        matched_hallucination=False,
        reason=None,
        warnings=warnings,
    )
