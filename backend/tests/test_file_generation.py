"""Tests for visual, PPTX, and transcript export generators."""

from __future__ import annotations

import io

from PIL import Image
from pptx import Presentation

from app.utils.file_generation import (
    format_transcript_srt,
    format_transcript_txt,
    format_transcript_vtt,
    generate_highlight_card_png,
    generate_podcast_poster_png,
    generate_presentation_pptx,
)


def test_generate_highlight_card_png() -> None:
    png_bytes = generate_highlight_card_png(
        quote_text="Consistency beats intensity when building creator tools.",
        episode_title="Building AI Workflows",
        speaker="SPEAKER_00",
        timestamp_seconds=125.0,
        theme="midnight",
        size=(1080, 1080),
    )
    assert png_bytes.startswith(b"\x89PNG")
    img = Image.open(io.BytesIO(png_bytes))
    assert img.size == (1080, 1080)


def test_generate_podcast_poster_png() -> None:
    png_bytes = generate_podcast_poster_png(
        title="PodVision Deep Dive",
        subtitle="How audio transforms into structured visual assets.",
        topics=["AI", "Podcasting", "Design"],
        duration_seconds=1845,
        host_label="Episode 12",
        theme="emerald",
    )
    assert png_bytes.startswith(b"\x89PNG")
    img = Image.open(io.BytesIO(png_bytes))
    assert img.size == (1200, 1200)


def test_generate_presentation_pptx() -> None:
    pptx_bytes = generate_presentation_pptx(
        title="AI Podcasting",
        subtitle="Key episode takeaways",
        slides_data=[
            {
                "title": "Why Transcripts Matter",
                "bullets": ["Searchable audio", "Accessibility", "Content repurposing"],
                "speaker_notes": "Emphasize accessibility.",
            }
        ],
        quotes=[{"text": "Audio is the starting point.", "speaker": "Host"}],
        chapters=[{"title": "Intro", "start": 0}],
    )
    prs = Presentation(io.BytesIO(pptx_bytes))
    # Cover + 1 content slide + chapters slide + quotes slide = 4 slides
    assert len(prs.slides) == 4


def test_transcript_export_formats() -> None:
    segments = [
        {"start": 0.0, "end": 2.5, "speaker": "SPEAKER_00", "text": "Hello world."},
        {"start": 3.0, "end": 6.0, "speaker": "SPEAKER_01", "text": "Welcome back."},
    ]
    srt = format_transcript_srt(segments)
    assert "00:00:00,000 --> 00:00:02,500" in srt
    assert "SPEAKER_00: Hello world." in srt

    vtt = format_transcript_vtt(segments)
    assert vtt.startswith("WEBVTT")
    assert "00:00:03.000 --> 00:00:06.000" in vtt

    txt = format_transcript_txt(segments)
    assert "[00:00] SPEAKER_00: Hello world." in txt
