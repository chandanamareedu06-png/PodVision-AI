"""Tests for backend/app/utils/audio.py."""

from __future__ import annotations

import io
import os
import tempfile

import pytest

from app.utils.audio import (
    AudioValidationError,
    extract_audio_metadata,
    format_timestamp_mmss,
    format_timestamp_srt,
    format_timestamp_vtt,
    matches_audio_signature,
    sanitize_filename,
    validate_audio_upload,
)
from tests.conftest import make_wav_bytes


def test_sanitize_filename_removes_traversal_and_unsafe_chars() -> None:
    assert sanitize_filename("../../evil dir/my podcast (ep #1).MP3") == "my_podcast_ep_1.mp3"


def test_validate_audio_upload_accepts_valid_wav() -> None:
    wav_bytes = make_wav_bytes(0.2, 16000)
    stream = io.BytesIO(wav_bytes)
    safe_name, ext, mime, size = validate_audio_upload(
        filename="episode 1.wav",
        mime_type="audio/wav",
        stream=stream,
        max_size_bytes=5 * 1024 * 1024,
    )
    assert safe_name == "episode_1.wav"
    assert ext == "wav"
    assert mime == "audio/wav"
    assert size == len(wav_bytes)
    assert stream.tell() == 0


def test_validate_audio_upload_rejects_unsupported_extension() -> None:
    with pytest.raises(AudioValidationError) as exc:
        validate_audio_upload(
            filename="script.exe",
            mime_type="application/octet-stream",
            stream=io.BytesIO(b"MZfake"),
            max_size_bytes=1024,
        )
    assert exc.value.error_code == "UNSUPPORTED_AUDIO_FORMAT"


def test_validate_audio_upload_rejects_disguised_file() -> None:
    with pytest.raises(AudioValidationError) as exc:
        validate_audio_upload(
            filename="fake.wav",
            mime_type="audio/wav",
            stream=io.BytesIO(b"this is definitely not a wav file"),
            max_size_bytes=1024 * 1024,
        )
    assert exc.value.error_code == "INVALID_AUDIO_SIGNATURE"


def test_validate_audio_upload_rejects_empty_and_oversized() -> None:
    with pytest.raises(AudioValidationError) as exc:
        validate_audio_upload(
            filename="empty.wav",
            mime_type="audio/wav",
            stream=io.BytesIO(b""),
            max_size_bytes=1024,
        )
    assert exc.value.error_code == "EMPTY_AUDIO_FILE"

    big = make_wav_bytes(0.1, 16000)
    with pytest.raises(AudioValidationError) as exc2:
        validate_audio_upload(
            filename="big.wav",
            mime_type="audio/wav",
            stream=io.BytesIO(big),
            max_size_bytes=16,
        )
    assert exc2.value.error_code == "FILE_TOO_LARGE"


def test_magic_byte_signatures() -> None:
    assert matches_audio_signature(b"ID3\x03\x00\x00\x00", "mp3")
    assert matches_audio_signature(b"\xff\xfb\x90\x00", "mp3")
    assert matches_audio_signature(b"\x00\x00\x00\x18ftypM4A ", "m4a")
    assert matches_audio_signature(b"OggS\x00\x02", "ogg")
    assert matches_audio_signature(b"fLaC\x00\x00", "flac")
    assert matches_audio_signature(b"\x1a\x45\xdf\xa3\x01", "webm")


def test_extract_audio_metadata_wave_fallback() -> None:
    wav_bytes = make_wav_bytes(0.5, 16000)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tf.write(wav_bytes)
        tmp_path = tf.name
    try:
        meta = extract_audio_metadata(tmp_path, filename="clip.wav", mime_type="audio/wav")
        assert meta.duration_seconds == pytest.approx(0.5, abs=0.05)
        assert meta.sample_rate == 16000
        assert meta.channels == 1
        assert meta.metadata_source in {"ffprobe", "wave"}
    finally:
        os.unlink(tmp_path)


def test_timestamp_formatting() -> None:
    assert format_timestamp_mmss(65) == "01:05"
    assert format_timestamp_mmss(3661) == "01:01:01"
    assert format_timestamp_srt(65.25) == "00:01:05,250"
    assert format_timestamp_vtt(65.25) == "00:01:05.250"
