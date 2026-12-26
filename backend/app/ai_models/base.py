"""Base interfaces, typed result models, and error types for AI providers.

Every AI provider is isolated behind these interfaces so routes and pipeline
services never depend directly on a specific vendor SDK. When credentials or
models are missing, providers raise ``ProviderNotConfiguredError`` rather than
returning mock or placeholder output.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any


SENTIMENT_DISCLAIMER = (
    "Sentiment and emotion labels are automated model estimates, not objective facts."
)


class AIProviderError(RuntimeError):
    """Base error raised by AI provider integrations."""

    error_code: str = "AI_PROVIDER_ERROR"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        super().__init__(message)
        if error_code:
            self.error_code = error_code


class ProviderNotConfiguredError(AIProviderError):
    """Raised when required provider credentials, models, or packages are absent."""

    error_code: str = "PROVIDER_NOT_CONFIGURED"


class ProviderRequestError(AIProviderError):
    """Raised when a configured AI provider fails or returns invalid output."""

    error_code: str = "PROVIDER_REQUEST_FAILED"


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str
    speaker: str | None = None
    confidence: float | None = None
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    compression_ratio: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TranscriptionResult:
    full_text: str
    segments: list[TranscriptSegment]
    language: str | None = None
    duration_seconds: float | None = None
    provider: str = ""
    model: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "full_text": self.full_text,
            "segments": [s.to_dict() for s in self.segments],
            "language": self.language,
            "duration_seconds": self.duration_seconds,
            "provider": self.provider,
            "model": self.model,
        }


@dataclass
class DiarizationTurn:
    speaker: str
    start: float
    end: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DiarizationResult:
    status: str  # "completed" | "unavailable" | "failed"
    turns: list[DiarizationTurn] = field(default_factory=list)
    speakers: list[str] = field(default_factory=list)
    provider: str = ""
    model: str = ""
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "turns": [t.to_dict() for t in self.turns],
            "speakers": list(self.speakers),
            "provider": self.provider,
            "model": self.model,
            "reason": self.reason,
        }


@dataclass
class SummaryBundle:
    short: str
    medium: str
    detailed: str
    key_takeaways: list[str] = field(default_factory=list)
    provider: str = ""
    model: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TopicItem:
    name: str
    description: str = ""
    subtopics: list[str] = field(default_factory=list)
    relevance_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChapterItem:
    title: str
    summary: str
    start: float
    end: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class QuoteItem:
    text: str
    speaker: str | None = None
    timestamp: float | None = None
    context: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SentimentSegment:
    label: str
    score: float
    start: float | None = None
    end: float | None = None
    emotion: str | None = None
    excerpt: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SentimentEstimate:
    overall_label: str
    overall_score: float
    distribution: dict[str, float]
    dominant_emotions: list[str] = field(default_factory=list)
    segments: list[SentimentSegment] = field(default_factory=list)
    is_model_prediction: bool = True
    disclaimer: str = SENTIMENT_DISCLAIMER
    provider: str = ""
    model: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_label": self.overall_label,
            "overall_score": self.overall_score,
            "distribution": self.distribution,
            "dominant_emotions": list(self.dominant_emotions),
            "segments": [s.to_dict() for s in self.segments],
            "is_model_prediction": True,
            "disclaimer": self.disclaimer or SENTIMENT_DISCLAIMER,
            "provider": self.provider,
            "model": self.model,
        }


@dataclass
class QuizItem:
    question: str
    options: list[str]
    correct_answer_index: int
    explanation: str = ""
    difficulty: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ContentGenerationResult:
    data: dict[str, Any]
    provider: str = ""
    model: str = ""


class TranscriptionProvider(ABC):
    """Interface for Whisper-compatible speech-to-text providers."""

    name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when required credentials or local models are available."""

    @abstractmethod
    def transcribe(
        self,
        audio_path: str,
        *,
        language: str | None = None,
    ) -> TranscriptionResult:
        """Transcribe ``audio_path`` and return timestamped segments."""


class DiarizationProvider(ABC):
    """Interface for optional speaker diarization providers."""

    name: str = "base"

    @abstractmethod
    def is_available(self) -> tuple[bool, str | None]:
        """Return (available, reason_if_unavailable)."""

    @abstractmethod
    def diarize(self, audio_path: str) -> DiarizationResult:
        """Identify speaker turns in ``audio_path``."""


class LLMProvider(ABC):
    """Interface for text generation / podcast insight extraction providers."""

    name: str = "base"
    model: str = ""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when provider credentials and model name are configured."""

    @abstractmethod
    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Run a prompt and parse a structured JSON object response."""

    def generate_summaries(
        self,
        transcript_text: str,
        title: str = "",
        *,
        language: str | None = None,
        is_short_audio: bool = False,
    ) -> SummaryBundle:
        word_count = len((transcript_text or "").split())
        concise_mode = is_short_audio or word_count < 80
        lang_label = (language or "").strip()
        lang_instruction = (
            f"The transcript language is '{lang_label}'. Preserve the original meaning, "
            "cultural context, names, and technical terms accurately. "
            "If the transcript is in Telugu (or Telugu-English mixed speech), write a faithful "
            "English summary preserving exact spoken intent without omitting key points or "
            "mistranslating idioms. "
            if lang_label and lang_label.lower() not in {"en", "english"}
            else (
                "If the transcript contains Telugu, Hindi, or code-switched speech, preserve "
                "the exact original meaning, names, and facts without inventing commentary. "
            )
        )
        if concise_mode:
            length_spec = (
                "This is a SHORT audio transcript. Keep summaries strictly proportional and concise:\n"
                "- short: 1 concise factual sentence\n"
                "- medium: 2-3 concise sentences covering the exact spoken points\n"
                "- detailed: 1 focused paragraph capturing every real point mentioned (do NOT pad with filler or speculation)\n"
                "- key_takeaways: 1-3 concrete points directly stated in the transcript."
            )
        else:
            length_spec = (
                "- short: 2-3 crisp sentences capturing the central topic and conclusion\n"
                "- medium: 1 substantive paragraph synthesizing the main discussion points\n"
                "- detailed: 2-4 clear paragraphs covering all major arguments, facts, names, and examples from start to finish\n"
                "- key_takeaways: 3-6 specific, concrete takeaways grounded strictly in actual discussion points."
            )

        system = (
            "You are a precise podcast editor. Respond ONLY with a valid JSON object matching: "
            '{"short": str, "medium": str, "detailed": str, "key_takeaways": [str]}. '
            "STRICT ACCURACY RULES:\n"
            "1. Use ONLY information explicitly stated in the supplied transcript.\n"
            "2. NEVER invent topics, speaker intentions, conclusions, gratitude, or sign-off commentary not supported by the text.\n"
            "3. Never pad short clips with generic meta-commentary such as 'the episode is brief' or 'listeners are left with...'.\n"
            f"4. {lang_instruction}"
        )
        user = (
            f"Episode title: {title or 'Untitled Podcast'}\n"
            f"Transcript word count: {word_count}\n"
            f"Detected language: {lang_label or 'unknown'}\n\n"
            f"Length guidelines:\n{length_spec}\n\n"
            f"Complete transcript:\n{transcript_text}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=3072, temperature=0.1)
        return SummaryBundle(
            short=str(data.get("short", "")).strip(),
            medium=str(data.get("medium", "")).strip(),
            detailed=str(data.get("detailed", "")).strip(),
            key_takeaways=[str(x).strip() for x in data.get("key_takeaways", []) if str(x).strip()],
            provider=self.name,
            model=self.model,
        )

    def extract_topics(self, transcript_text: str) -> list[TopicItem]:
        system = (
            "You are a podcast analyst. Respond ONLY with a valid JSON object matching: "
            '{"topics": [{"name": str, "description": str, "subtopics": [str], '
            '"relevance_score": float}]}. Relevance scores are between 0.0 and 1.0. '
            "Extract ONLY topics explicitly discussed in the transcript; never invent topics "
            "or extrapolate from titles alone. Preserve original meaning for Telugu or multilingual speech."
        )
        user = (
            "Extract the main topics and subtopics explicitly discussed in this complete transcript.\n\n"
            f"Transcript:\n{transcript_text}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=1536, temperature=0.1)
        items: list[TopicItem] = []
        for raw in data.get("topics", []):
            if not isinstance(raw, dict) or not raw.get("name"):
                continue
            score = raw.get("relevance_score")
            items.append(
                TopicItem(
                    name=str(raw["name"]).strip(),
                    description=str(raw.get("description", "")).strip(),
                    subtopics=[str(s).strip() for s in raw.get("subtopics", []) if str(s).strip()],
                    relevance_score=float(score) if score is not None else None,
                )
            )
        return items

    def extract_chapters(
        self,
        segments: list[TranscriptSegment],
        duration_seconds: float | None = None,
    ) -> list[ChapterItem]:
        formatted = "\n".join(
            f"[{seg.start:.1f}s - {seg.end:.1f}s]{f' {seg.speaker}:' if seg.speaker else ''} {seg.text}"
            for seg in segments
        )
        system = (
            "You are a podcast producer. Respond ONLY with a valid JSON object matching: "
            '{"chapters": [{"title": str, "summary": str, "start": float, "end": float}]}. '
            "Timestamps must be in seconds within the episode duration."
        )
        user = (
            f"Episode duration (seconds): {duration_seconds if duration_seconds is not None else 'unknown'}\n"
            "Segment the transcript into logical chapters with accurate start/end timestamps.\n\n"
            f"Timestamped transcript:\n{formatted}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=1536)
        items: list[ChapterItem] = []
        for raw in data.get("chapters", []):
            if not isinstance(raw, dict) or not raw.get("title"):
                continue
            try:
                start_val = float(raw.get("start", 0.0))
            except (TypeError, ValueError):
                start_val = 0.0
            end_raw = raw.get("end")
            try:
                end_val = float(end_raw) if end_raw is not None else None
            except (TypeError, ValueError):
                end_val = None
            items.append(
                ChapterItem(
                    title=str(raw["title"]).strip(),
                    summary=str(raw.get("summary", "")).strip(),
                    start=max(0.0, start_val),
                    end=end_val,
                )
            )
        return items

    def extract_quotes(self, segments: list[TranscriptSegment]) -> list[QuoteItem]:
        formatted = "\n".join(
            f"[{seg.start:.1f}s]{f' {seg.speaker}:' if seg.speaker else ''} {seg.text}"
            for seg in segments
        )
        system = (
            "You are a podcast editor. Respond ONLY with a valid JSON object matching: "
            '{"quotes": [{"text": str, "speaker": str|null, "timestamp": float|null, "context": str}]}. '
            "Only extract verbatim or near-verbatim notable quotes present in the transcript."
        )
        user = (
            "Extract 3 to 8 memorable, quotable lines from this transcript.\n\n"
            f"Timestamped transcript:\n{formatted}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=1536)
        items: list[QuoteItem] = []
        for raw in data.get("quotes", []):
            if not isinstance(raw, dict) or not raw.get("text"):
                continue
            ts = raw.get("timestamp")
            try:
                ts_val = float(ts) if ts is not None else None
            except (TypeError, ValueError):
                ts_val = None
            speaker = raw.get("speaker")
            items.append(
                QuoteItem(
                    text=str(raw["text"]).strip(),
                    speaker=str(speaker).strip() if speaker else None,
                    timestamp=ts_val,
                    context=str(raw.get("context", "")).strip(),
                )
            )
        return items

    def estimate_sentiment(self, segments: list[TranscriptSegment]) -> SentimentEstimate:
        formatted = "\n".join(
            f"[{seg.start:.1f}s - {seg.end:.1f}s] {seg.text}" for seg in segments
        )
        system = (
            "You are a sentiment estimation assistant. Respond ONLY with a valid JSON object matching: "
            '{"overall_label": "positive"|"neutral"|"negative"|"mixed", '
            '"overall_score": float (-1.0 to 1.0), '
            '"distribution": {"positive": float, "neutral": float, "negative": float}, '
            '"dominant_emotions": [str], '
            '"segments": [{"label": str, "score": float, "start": float, "end": float, '
            '"emotion": str, "excerpt": str}]}. '
            "Distribution values should sum to approximately 1.0."
        )
        user = (
            "Estimate the sentiment and emotional tone across this podcast transcript. "
            "Treat all labels as probabilistic model predictions.\n\n"
            f"Transcript:\n{formatted}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=2048)
        raw_dist = data.get("distribution") if isinstance(data.get("distribution"), dict) else {}
        distribution = {
            k: round(float(raw_dist.get(k, 0.0)), 4)
            for k in ("positive", "neutral", "negative")
        }
        seg_items: list[SentimentSegment] = []
        for raw in data.get("segments", []):
            if not isinstance(raw, dict):
                continue
            try:
                score = float(raw.get("score", 0.0))
            except (TypeError, ValueError):
                score = 0.0
            seg_items.append(
                SentimentSegment(
                    label=str(raw.get("label", "neutral")).strip().lower(),
                    score=max(-1.0, min(1.0, score)),
                    start=float(raw["start"]) if raw.get("start") is not None else None,
                    end=float(raw["end"]) if raw.get("end") is not None else None,
                    emotion=str(raw.get("emotion", "")).strip() or None,
                    excerpt=str(raw.get("excerpt", "")).strip(),
                )
            )
        try:
            overall_score = max(-1.0, min(1.0, float(data.get("overall_score", 0.0))))
        except (TypeError, ValueError):
            overall_score = 0.0
        return SentimentEstimate(
            overall_label=str(data.get("overall_label", "neutral")).strip().lower(),
            overall_score=overall_score,
            distribution=distribution,
            dominant_emotions=[
                str(e).strip() for e in data.get("dominant_emotions", []) if str(e).strip()
            ],
            segments=seg_items,
            is_model_prediction=True,
            disclaimer=SENTIMENT_DISCLAIMER,
            provider=self.name,
            model=self.model,
        )

    def generate_social_captions(
        self,
        transcript_text: str,
        *,
        title: str = "",
        platforms: list[str] | None = None,
        tone: str = "engaging",
    ) -> dict[str, Any]:
        target_platforms = platforms or ["linkedin", "x", "instagram", "youtube"]
        system = (
            "You are a social media strategist for podcasts. Respond ONLY with a valid JSON object matching: "
            '{"captions": {platform: {"text": str, "hashtags": [str], "cta": str}}}. '
            "Only include facts supported by the transcript."
        )
        user = (
            f"Episode title: {title or 'Untitled Podcast'}\n"
            f"Desired tone: {tone}\n"
            f"Target platforms: {', '.join(target_platforms)}\n\n"
            f"Generate platform-appropriate promotional captions using the transcript:\n{transcript_text}"
        )
        return self.complete_json(system_prompt=system, user_prompt=user, max_tokens=1536)

    def generate_slide_outline(
        self,
        transcript_text: str,
        *,
        title: str = "",
        slide_count: int = 8,
    ) -> list[dict[str, Any]]:
        system = (
            "You are a presentation designer. Respond ONLY with a valid JSON object matching: "
            '{"slides": [{"title": str, "bullets": [str], "speaker_notes": str}]}. '
            "Keep each bullet concise and grounded in the transcript."
        )
        user = (
            f"Episode title: {title or 'Untitled Podcast'}\n"
            f"Create an outline with {slide_count} slides including a title slide concept and closing takeaways.\n\n"
            f"Transcript:\n{transcript_text}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=2048)
        slides = data.get("slides", [])
        return [s for s in slides if isinstance(s, dict) and s.get("title")]

    def generate_quiz(
        self,
        transcript_text: str,
        *,
        question_count: int = 5,
        difficulty: str = "medium",
    ) -> list[QuizItem]:
        system = (
            "You are an educator creating a comprehension quiz from a podcast transcript. "
            "Respond ONLY with a valid JSON object matching: "
            '{"questions": [{"question": str, "options": [str, str, str, str], '
            '"correct_answer_index": int, "explanation": str, "difficulty": str}]}.'
        )
        user = (
            f"Generate {question_count} multiple-choice questions at {difficulty} difficulty "
            "strictly from the transcript.\n\n"
            f"Transcript:\n{transcript_text}"
        )
        data = self.complete_json(system_prompt=system, user_prompt=user, max_tokens=2048)
        items: list[QuizItem] = []
        for raw in data.get("questions", []):
            if not isinstance(raw, dict) or not raw.get("question"):
                continue
            options = [str(o).strip() for o in raw.get("options", []) if str(o).strip()]
            if len(options) < 2:
                continue
            try:
                correct_idx = int(raw.get("correct_answer_index", 0))
            except (TypeError, ValueError):
                correct_idx = 0
            correct_idx = max(0, min(len(options) - 1, correct_idx))
            items.append(
                QuizItem(
                    question=str(raw["question"]).strip(),
                    options=options,
                    correct_answer_index=correct_idx,
                    explanation=str(raw.get("explanation", "")).strip(),
                    difficulty=str(raw.get("difficulty", difficulty)).strip().lower(),
                )
            )
        return items


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from an LLM response, handling optional code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        raise ProviderRequestError("LLM response JSON was not an object.")
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        candidate = cleaned[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise ProviderRequestError(
                f"Failed to parse JSON object from AI provider response: {exc}"
            ) from exc

    raise ProviderRequestError("AI provider did not return a valid JSON object.")
