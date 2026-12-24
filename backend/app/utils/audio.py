"""Audio upload validation, metadata extraction, and timestamp utilities."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, BinaryIO, Sequence


DEFAULT_ALLOWED_EXTENSIONS = ("mp3", "wav", "m4a", "aac", "ogg", "flac", "webm")

MIME_BY_EXTENSION: dict[str, str] = {
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
    "m4a": "audio/mp4",
    "aac": "audio/aac",
    "ogg": "audio/ogg",
    "flac": "audio/flac",
    "webm": "audio/webm",
}

ALLOWED_MIME_PREFIXES = (
    "audio/",
    "video/webm",  # browsers often label WebM audio recordings as video/webm
    "video/mp4",   # some tools send M4A as video/mp4
    "application/octet-stream",
    "application/ogg",
)


class AudioValidationError(ValueError):
    """Raised when an uploaded audio file fails validation."""

    def __init__(self, message: str, error_code: str = "INVALID_AUDIO_FILE") -> None:
        super().__init__(message)
        self.error_code = error_code


@dataclass
class AudioMetadata:
    filename: str
    extension: str
    mime_type: str
    size_bytes: int
    duration_seconds: float | None = None
    sample_rate: int | None = None
    channels: int | None = None
    codec: str | None = None
    bitrate: int | None = None
    metadata_source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    base = Path(filename or "audio").name
    stem = Path(base).stem
    ext = Path(base).suffix.lower()
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "podcast_audio"
    safe_ext = re.sub(r"[^a-z0-9.]+", "", ext)
    return f"{safe_stem[:80]}{safe_ext}"


def get_extension(filename: str) -> str:
    """Return the lowercase extension without a leading dot."""
    return Path(filename or "").suffix.lower().lstrip(".")


def matches_audio_signature(header: bytes, extension: str) -> bool:
    """Check leading magic bytes for common audio container formats."""
    if not header:
        return False

    ext = extension.lower().lstrip(".")
    if ext == "wav":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    if ext == "mp3":
        if header.startswith(b"ID3"):
            return True
        # MPEG audio frame sync: 11 set bits (0xFF followed by 0xE0 mask)
        return len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
    if ext == "m4a":
        return len(header) >= 12 and header[4:8] == b"ftyp"
    if ext == "ogg":
        return header.startswith(b"OggS")
    if ext == "flac":
        return header.startswith(b"fLaC")
    if ext == "webm":
        return header.startswith(b"\x1a\x45\xdf\xa3")
    if ext == "aac":
        # ADTS syncword or MP4 container
        if len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xF0) == 0xF0:
            return True
        return len(header) >= 12 and header[4:8] == b"ftyp"
    return True


def validate_audio_upload(
    *,
    filename: str,
    mime_type: str | None,
    stream: BinaryIO,
    max_size_bytes: int,
    allowed_extensions: Sequence[str] = DEFAULT_ALLOWED_EXTENSIONS,
) -> tuple[str, str, str, int]:
    """Validate an uploaded audio stream and return (safe_name, ext, mime, size_bytes).

    Leaves the stream positioned at byte 0.
    """
    if not filename or not filename.strip():
        raise AudioValidationError("Audio filename is required.", "MISSING_FILENAME")

    safe_name = sanitize_filename(filename)
    ext = get_extension(safe_name)
    normalized_allowed = tuple(e.lower().lstrip(".") for e in allowed_extensions)

    if not ext or ext not in normalized_allowed:
        raise AudioValidationError(
            f"Unsupported audio format '.{ext or 'unknown'}'. "
            f"Allowed formats: {', '.join(e.upper() for e in normalized_allowed)}.",
            "UNSUPPORTED_AUDIO_FORMAT",
        )

    normalized_mime = (mime_type or "").split(";", 1)[0].strip().lower()
    if normalized_mime and not any(
        normalized_mime.startswith(prefix) for prefix in ALLOWED_MIME_PREFIXES
    ):
        raise AudioValidationError(
            f"Unsupported MIME type '{normalized_mime}' for audio upload.",
            "UNSUPPORTED_MIME_TYPE",
        )

    # Measure size reliably without loading the entire file into RAM.
    stream.seek(0, os.SEEK_END)
    size_bytes = stream.tell()
    stream.seek(0)

    if size_bytes <= 0:
        raise AudioValidationError("Uploaded audio file is empty.", "EMPTY_AUDIO_FILE")

    if size_bytes > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise AudioValidationError(
            f"Audio file exceeds the maximum allowed size of {max_mb:.0f} MB.",
            "FILE_TOO_LARGE",
        )

    header = stream.read(32)
    stream.seek(0)
    if not matches_audio_signature(header, ext):
        raise AudioValidationError(
            f"File content does not match a valid {ext.upper()} audio header.",
            "INVALID_AUDIO_SIGNATURE",
        )

    resolved_mime = (
        normalized_mime
        if normalized_mime and normalized_mime != "application/octet-stream"
        else MIME_BY_EXTENSION.get(ext, "application/octet-stream")
    )
    return safe_name, ext, resolved_mime, size_bytes


def extract_audio_metadata(
    file_path: str,
    *,
    filename: str = "",
    mime_type: str = "",
) -> AudioMetadata:
    """Extract duration/format metadata using ffprobe, librosa, or stdlib wave."""
    path = Path(file_path)
    safe_name = sanitize_filename(filename or path.name)
    ext = get_extension(safe_name or path.name)
    size_bytes = path.stat().st_size if path.exists() else 0
    resolved_mime = mime_type or MIME_BY_EXTENSION.get(ext, "application/octet-stream")

    meta = AudioMetadata(
        filename=safe_name,
        extension=ext,
        mime_type=resolved_mime,
        size_bytes=size_bytes,
    )

    # 1. Try ffprobe (most accurate across all container formats)
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin and path.exists():
        try:
            proc = subprocess.run(
                [
                    ffprobe_bin,
                    "-v",
                    "error",
                    "-print_format",
                    "json",
                    "-show_format",
                    "-show_streams",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                probe = json.loads(proc.stdout)
                fmt = probe.get("format", {})
                if fmt.get("duration") is not None:
                    meta.duration_seconds = round(float(fmt["duration"]), 2)
                if fmt.get("bit_rate") is not None:
                    meta.bitrate = int(fmt["bit_rate"])
                for stream in probe.get("streams", []):
                    if stream.get("codec_type") == "audio":
                        if stream.get("sample_rate") is not None:
                            meta.sample_rate = int(stream["sample_rate"])
                        if stream.get("channels") is not None:
                            meta.channels = int(stream["channels"])
                        if stream.get("codec_name"):
                            meta.codec = str(stream["codec_name"])
                        if meta.duration_seconds is None and stream.get("duration") is not None:
                            meta.duration_seconds = round(float(stream["duration"]), 2)
                        break
                meta.metadata_source = "ffprobe"
                return meta
        except Exception:
            pass

    # 2. Try stdlib wave for WAV files (fast, zero extra deps)
    if ext == "wav" and path.exists():
        try:
            with wave.open(str(path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                meta.sample_rate = rate
                meta.channels = wf.getnchannels()
                meta.codec = "pcm"
                if rate > 0:
                    meta.duration_seconds = round(frames / float(rate), 2)
                meta.metadata_source = "wave"
                return meta
        except Exception:
            pass

    # 3. Try librosa if installed
    try:
        import librosa

        duration = librosa.get_duration(path=str(path))
        meta.duration_seconds = round(float(duration), 2)
        meta.metadata_source = "librosa"
        return meta
    except Exception:
        pass

    return meta


def convert_to_wav_mono_16k(input_path: str, output_path: str) -> bool:
    """Convert audio to 16 kHz mono WAV via FFmpeg if available.

    Returns True on success, False if FFmpeg is not installed or conversion fails.
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin or not os.path.isfile(input_path):
        return False

    try:
        proc = subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                input_path,
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "wav",
                output_path,
            ],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        return proc.returncode == 0 and os.path.isfile(output_path)
    except Exception:
        return False


def format_timestamp_mmss(seconds: float | None) -> str:
    """Format seconds as ``MM:SS`` or ``HH:MM:SS``."""
    if seconds is None:
        return "00:00"
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_timestamp_srt(seconds: float) -> str:
    """Format seconds as ``HH:MM:SS,mmm`` for SRT subtitles."""
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def format_timestamp_vtt(seconds: float) -> str:
    """Format seconds as ``HH:MM:SS.mmm`` for WebVTT subtitles."""
    return format_timestamp_srt(seconds).replace(",", ".")
