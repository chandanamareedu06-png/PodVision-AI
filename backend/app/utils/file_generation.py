"""Asset & export file generation utilities for PodVision AI (Member 3).

Generates genuine downloadable assets from real podcast content:
- Highlight cards (PNG via Pillow)
- Podcast cover poster (PNG via Pillow)
- PowerPoint presentation deck (PPTX via python-pptx)
- PDF episode report (PDF via ReportLab)
- Transcript exports (SRT, VTT, TXT, JSON)
"""

from __future__ import annotations

import io
import json
import textwrap
from typing import Any

from app.utils.audio import (
    format_timestamp_mmss,
    format_timestamp_srt,
    format_timestamp_vtt,
)


class FileGenerationError(RuntimeError):
    """Raised when an asset cannot be generated (e.g. missing optional library)."""

    def __init__(self, message: str, error_code: str = "FILE_GENERATION_FAILED") -> None:
        super().__init__(message)
        self.error_code = error_code


THEME_PALETTES: dict[str, dict[str, tuple[int, int, int]]] = {
    "midnight": {
        "bg_top": (15, 23, 42),
        "bg_bottom": (30, 27, 75),
        "accent": (129, 140, 248),
        "accent_soft": (49, 46, 129),
        "text": (248, 250, 252),
        "muted": (148, 163, 184),
    },
    "emerald": {
        "bg_top": (6, 44, 34),
        "bg_bottom": (15, 23, 42),
        "accent": (52, 211, 153),
        "accent_soft": (6, 95, 70),
        "text": (240, 253, 250),
        "muted": (148, 163, 184),
    },
    "sunset": {
        "bg_top": (67, 20, 7),
        "bg_bottom": (30, 27, 75),
        "accent": (251, 146, 60),
        "accent_soft": (124, 45, 18),
        "text": (255, 247, 237),
        "muted": (214, 211, 209),
    },
    "light": {
        "bg_top": (248, 250, 252),
        "bg_bottom": (226, 232, 240),
        "accent": (79, 70, 229),
        "accent_soft": (224, 231, 255),
        "text": (15, 23, 42),
        "muted": (71, 85, 105),
    },
}


def _load_font(size: int, bold: bool = False) -> Any:
    from PIL import ImageFont

    candidates = (
        [
            "arialbd.ttf",
            "DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
        ]
        if bold
        else [
            "arial.ttf",
            "DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
        ]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _create_gradient_image(
    width: int,
    height: int,
    top_rgb: tuple[int, int, int],
    bottom_rgb: tuple[int, int, int],
) -> Any:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (width, height), top_rgb)
    draw = ImageDraw.Draw(img)
    for y in range(height):
        ratio = y / max(1, height - 1)
        color = (
            int(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * ratio),
            int(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * ratio),
            int(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * ratio),
        )
        draw.line([(0, y), (width, y)], fill=color)
    return img


def generate_highlight_card_png(
    *,
    quote_text: str,
    episode_title: str,
    speaker: str | None = None,
    timestamp_seconds: float | None = None,
    brand_label: str = "PodVision AI",
    theme: str = "midnight",
    size: tuple[int, int] = (1080, 1080),
) -> bytes:
    """Render a polished visual highlight card PNG using Pillow."""
    try:
        from PIL import ImageDraw
    except ImportError as exc:
        raise FileGenerationError(
            "Pillow is required to generate highlight cards.", "MISSING_DEPENDENCY"
        ) from exc

    palette = THEME_PALETTES.get(theme, THEME_PALETTES["midnight"])
    width, height = size
    img = _create_gradient_image(width, height, palette["bg_top"], palette["bg_bottom"])
    draw = ImageDraw.Draw(img)

    pad = max(60, width // 14)

    # Top accent bar
    draw.rounded_rectangle(
        [(pad, pad), (pad + 120, pad + 10)],
        radius=5,
        fill=palette["accent"],
    )

    # Decorative background ring
    draw.ellipse(
        [(width - 260, -100), (width + 120, 280)],
        outline=palette["accent_soft"],
        width=6,
    )

    brand_font = _load_font(28, bold=True)
    quote_mark_font = _load_font(120, bold=True)
    body_font = _load_font(44 if len(quote_text) < 180 else 36, bold=True)
    meta_font = _load_font(28, bold=False)
    small_font = _load_font(24, bold=True)

    draw.text((pad, pad + 26), brand_label.upper(), fill=palette["accent"], font=brand_font)

    # Large opening quote mark
    draw.text((pad, pad + 110), "“", fill=palette["accent"], font=quote_mark_font)

    # Wrapped quote body
    wrap_width = 28 if len(quote_text) < 180 else 36
    wrapped = textwrap.wrap(quote_text.strip(), width=wrap_width)[:9]
    y_cursor = pad + 240
    line_height = 60 if len(quote_text) < 180 else 48
    for line in wrapped:
        draw.text((pad, y_cursor), line, fill=palette["text"], font=body_font)
        y_cursor += line_height

    # Footer divider
    footer_y = height - pad - 110
    draw.line([(pad, footer_y), (width - pad, footer_y)], fill=palette["accent_soft"], width=3)

    if speaker:
        draw.text((pad, footer_y + 22), f"— {speaker}", fill=palette["accent"], font=meta_font)
        title_y = footer_y + 62
    else:
        title_y = footer_y + 30

    short_title = (episode_title or "Podcast Highlight").strip()
    if len(short_title) > 52:
        short_title = short_title[:49].rstrip() + "..."
    draw.text((pad, title_y), short_title, fill=palette["muted"], font=meta_font)

    if timestamp_seconds is not None:
        ts_label = format_timestamp_mmss(timestamp_seconds)
        badge_w = 136
        badge_h = 46
        bx = width - pad - badge_w
        by = footer_y + 26
        draw.rounded_rectangle(
            [(bx, by), (bx + badge_w, by + badge_h)],
            radius=23,
            fill=palette["accent_soft"],
            outline=palette["accent"],
            width=2,
        )
        draw.text((bx + 28, by + 10), ts_label, fill=palette["text"], font=small_font)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def generate_podcast_poster_png(
    *,
    title: str,
    subtitle: str = "",
    topics: list[str] | None = None,
    duration_seconds: float | None = None,
    host_label: str = "",
    brand_label: str = "PodVision AI",
    theme: str = "midnight",
    size: tuple[int, int] = (1200, 1200),
) -> bytes:
    """Render a podcast cover/poster PNG using Pillow."""
    try:
        from PIL import ImageDraw
    except ImportError as exc:
        raise FileGenerationError(
            "Pillow is required to generate podcast posters.", "MISSING_DEPENDENCY"
        ) from exc

    palette = THEME_PALETTES.get(theme, THEME_PALETTES["midnight"])
    width, height = size
    img = _create_gradient_image(width, height, palette["bg_top"], palette["bg_bottom"])
    draw = ImageDraw.Draw(img)
    pad = 84

    # Decorative outer frame accent
    draw.rounded_rectangle(
        [(36, 36), (width - 36, height - 36)],
        radius=36,
        outline=palette["accent_soft"],
        width=4,
    )

    # Stylized waveform bars
    wave_y = pad + 40
    bar_heights = [28, 56, 40, 88, 64, 112, 76, 48, 96, 60, 38, 72, 46, 26]
    bar_x = pad
    for idx, bh in enumerate(bar_heights):
        top = wave_y + (112 - bh) // 2
        draw.rounded_rectangle(
            [(bar_x, top), (bar_x + 12, top + bh)],
            radius=6,
            fill=palette["accent"] if idx % 2 == 0 else palette["accent_soft"],
        )
        bar_x += 24

    brand_font = _load_font(30, bold=True)
    title_font = _load_font(68 if len(title) < 42 else 54, bold=True)
    sub_font = _load_font(30, bold=False)
    chip_font = _load_font(24, bold=True)

    draw.text((pad + 360, wave_y + 38), brand_label.upper(), fill=palette["accent"], font=brand_font)

    # Main title
    wrap_w = 22 if len(title) < 42 else 28
    title_lines = textwrap.wrap((title or "Untitled Podcast").strip(), width=wrap_w)[:4]
    y_cursor = 320
    for line in title_lines:
        draw.text((pad, y_cursor), line, fill=palette["text"], font=title_font)
        y_cursor += 82 if len(title) < 42 else 68

    # Subtitle / summary snippet
    if subtitle:
        y_cursor += 28
        sub_lines = textwrap.wrap(subtitle.strip(), width=46)[:5]
        for line in sub_lines:
            draw.text((pad, y_cursor), line, fill=palette["muted"], font=sub_font)
            y_cursor += 42

    # Topic pills
    if topics:
        chip_x = pad
        chip_y = height - 260
        for topic in topics[:4]:
            label = topic.strip()
            if not label:
                continue
            if len(label) > 22:
                label = label[:19].rstrip() + "..."
            chip_w = max(130, len(label) * 15 + 44)
            if chip_x + chip_w > width - pad:
                break
            draw.rounded_rectangle(
                [(chip_x, chip_y), (chip_x + chip_w, chip_y + 52)],
                radius=26,
                fill=palette["accent_soft"],
                outline=palette["accent"],
                width=2,
            )
            draw.text((chip_x + 22, chip_y + 12), label, fill=palette["text"], font=chip_font)
            chip_x += chip_w + 16

    # Footer metadata
    footer_y = height - 148
    draw.line([(pad, footer_y), (width - pad, footer_y)], fill=palette["accent_soft"], width=3)
    meta_parts: list[str] = []
    if host_label:
        meta_parts.append(host_label)
    if duration_seconds is not None:
        meta_parts.append(f"Duration {format_timestamp_mmss(duration_seconds)}")
    if not meta_parts:
        meta_parts.append("Audio Episode")
    draw.text((pad, footer_y + 28), "  •  ".join(meta_parts), fill=palette["muted"], font=sub_font)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def generate_presentation_pptx(
    *,
    title: str,
    subtitle: str = "",
    slides_data: list[dict[str, Any]],
    quotes: list[dict[str, Any]] | None = None,
    chapters: list[dict[str, Any]] | None = None,
) -> bytes:
    """Build a 16:9 PowerPoint presentation (.pptx) using python-pptx."""
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise FileGenerationError(
            "python-pptx is required to generate presentations.", "MISSING_DEPENDENCY"
        ) from exc

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    bg_dark = RGBColor(15, 23, 42)
    accent = RGBColor(129, 140, 248)
    light_text = RGBColor(248, 250, 252)
    muted_text = RGBColor(148, 163, 184)
    body_dark = RGBColor(30, 41, 59)
    bg_light = RGBColor(248, 250, 252)

    def _set_bg(slide: Any, color: Any) -> None:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = color

    # Slide 1: Cover
    cover = prs.slides.add_slide(blank_layout)
    _set_bg(cover, bg_dark)

    bar = cover.shapes.add_shape(1, Inches(0.9), Inches(1.5), Inches(1.4), Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()

    title_box = cover.shapes.add_textbox(Inches(0.9), Inches(1.9), Inches(11.4), Inches(2.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title or "Podcast Presentation"
    p.font.size = Pt(46)
    p.font.bold = True
    p.font.color.rgb = light_text

    if subtitle:
        sub_box = cover.shapes.add_textbox(Inches(0.9), Inches(4.5), Inches(10.8), Inches(1.4))
        stf = sub_box.text_frame
        stf.word_wrap = True
        sp = stf.paragraphs[0]
        sp.text = subtitle
        sp.font.size = Pt(20)
        sp.font.color.rgb = muted_text

    brand_box = cover.shapes.add_textbox(Inches(0.9), Inches(6.4), Inches(6.0), Inches(0.5))
    bp = brand_box.text_frame.paragraphs[0]
    bp.text = "Generated by PodVision AI"
    bp.font.size = Pt(14)
    bp.font.color.rgb = accent

    # Content slides
    for item in slides_data:
        slide = prs.slides.add_slide(blank_layout)
        _set_bg(slide, bg_light)

        top_strip = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(0.14))
        top_strip.fill.solid()
        top_strip.fill.fore_color.rgb = accent
        top_strip.line.fill.background()

        hdr = slide.shapes.add_textbox(Inches(0.85), Inches(0.6), Inches(11.5), Inches(1.0))
        htf = hdr.text_frame
        htf.word_wrap = True
        hp = htf.paragraphs[0]
        hp.text = str(item.get("title", "Key Points"))
        hp.font.size = Pt(32)
        hp.font.bold = True
        hp.font.color.rgb = body_dark

        bullets = [str(b).strip() for b in item.get("bullets", []) if str(b).strip()]
        body_box = slide.shapes.add_textbox(Inches(1.0), Inches(1.85), Inches(11.2), Inches(4.8))
        btf = body_box.text_frame
        btf.word_wrap = True
        for idx, bullet in enumerate(bullets):
            bp_item = btf.paragraphs[0] if idx == 0 else btf.add_paragraph()
            bp_item.text = f"•  {bullet}"
            bp_item.font.size = Pt(20)
            bp_item.font.color.rgb = body_dark
            bp_item.space_after = Pt(16)

        notes = str(item.get("speaker_notes", "")).strip()
        if notes:
            slide.notes_slide.notes_text_frame.text = notes

    # Optional chapters slide
    if chapters:
        ch_slide = prs.slides.add_slide(blank_layout)
        _set_bg(ch_slide, bg_light)
        hdr = ch_slide.shapes.add_textbox(Inches(0.85), Inches(0.6), Inches(11.5), Inches(0.9))
        hp = hdr.text_frame.paragraphs[0]
        hp.text = "Episode Chapters"
        hp.font.size = Pt(32)
        hp.font.bold = True
        hp.font.color.rgb = body_dark

        body_box = ch_slide.shapes.add_textbox(Inches(1.0), Inches(1.75), Inches(11.2), Inches(5.0))
        btf = body_box.text_frame
        btf.word_wrap = True
        for idx, ch in enumerate(chapters[:10]):
            p_item = btf.paragraphs[0] if idx == 0 else btf.add_paragraph()
            ts = format_timestamp_mmss(ch.get("start"))
            p_item.text = f"[{ts}]  {ch.get('title', 'Chapter')}"
            p_item.font.size = Pt(19)
            p_item.font.color.rgb = body_dark
            p_item.space_after = Pt(12)

    # Optional notable quotes slide
    if quotes:
        q_slide = prs.slides.add_slide(blank_layout)
        _set_bg(q_slide, bg_dark)
        hdr = q_slide.shapes.add_textbox(Inches(0.85), Inches(0.6), Inches(11.5), Inches(0.9))
        hp = hdr.text_frame.paragraphs[0]
        hp.text = "Notable Quotes"
        hp.font.size = Pt(32)
        hp.font.bold = True
        hp.font.color.rgb = accent

        q_box = q_slide.shapes.add_textbox(Inches(1.0), Inches(1.85), Inches(11.2), Inches(4.8))
        qtf = q_box.text_frame
        qtf.word_wrap = True
        for idx, q in enumerate(quotes[:4]):
            qp = qtf.paragraphs[0] if idx == 0 else qtf.add_paragraph()
            speaker = f" — {q['speaker']}" if q.get("speaker") else ""
            qp.text = f"“{q.get('text', '')}”{speaker}"
            qp.font.size = Pt(20)
            qp.font.italic = True
            qp.font.color.rgb = light_text
            qp.space_after = Pt(22)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def generate_episode_pdf(
    *,
    title: str,
    metadata: dict[str, Any] | None = None,
    summary: dict[str, Any] | None = None,
    topics: list[dict[str, Any]] | None = None,
    chapters: list[dict[str, Any]] | None = None,
    quotes: list[dict[str, Any]] | None = None,
    sentiment: dict[str, Any] | None = None,
    transcript_segments: list[dict[str, Any]] | None = None,
) -> bytes:
    """Generate a structured PDF report using ReportLab."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError as exc:
        raise FileGenerationError(
            "ReportLab is required to generate PDF reports. Install 'reportlab'.",
            "MISSING_DEPENDENCY",
        ) from exc

    from xml.sax.saxutils import escape

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        spaceBefore=14,
        spaceAfter=6,
    )
    body = styles["BodyText"]

    story: list[Any] = [
        Paragraph(escape(title or "PodVision AI Episode Report"), styles["Title"]),
        Spacer(1, 0.15 * inch),
    ]

    if metadata:
        dur = metadata.get("duration_seconds")
        meta_line = f"Duration: {format_timestamp_mmss(dur)} | Format: {str(metadata.get('extension', '')).upper()}"
        story.append(Paragraph(escape(meta_line), body))
        story.append(Spacer(1, 0.12 * inch))

    if summary:
        story.append(Paragraph("Summary", heading))
        for label, key in (("Short", "short"), ("Medium", "medium"), ("Detailed", "detailed")):
            text = str(summary.get(key, "")).strip()
            if text:
                story.append(Paragraph(f"<b>{label}:</b> {escape(text)}", body))
                story.append(Spacer(1, 0.08 * inch))

    if topics:
        story.append(Paragraph("Topics", heading))
        for t in topics:
            name = escape(str(t.get("name", "")))
            subs = ", ".join(escape(str(s)) for s in t.get("subtopics", []))
            line = f"<b>{name}</b>" + (f" — {subs}" if subs else "")
            story.append(Paragraph(line, body))

    if chapters:
        story.append(Paragraph("Chapters", heading))
        for ch in chapters:
            ts = format_timestamp_mmss(ch.get("start"))
            story.append(
                Paragraph(
                    f"<b>[{ts}] {escape(str(ch.get('title', '')))}</b>: "
                    f"{escape(str(ch.get('summary', '')))}",
                    body,
                )
            )

    if quotes:
        story.append(Paragraph("Notable Quotes", heading))
        for q in quotes:
            speaker = f" — {escape(str(q['speaker']))}" if q.get("speaker") else ""
            story.append(Paragraph(f"“{escape(str(q.get('text', '')))}”{speaker}", body))

    if sentiment:
        story.append(Paragraph("Sentiment Estimate (Model Prediction)", heading))
        disclaimer = escape(
            str(
                sentiment.get(
                    "disclaimer",
                    "Sentiment and emotion labels are automated model estimates, not objective facts.",
                )
            )
        )
        story.append(
            Paragraph(
                f"Overall: <b>{escape(str(sentiment.get('overall_label', 'unknown')))}</b> "
                f"(score {sentiment.get('overall_score', 0.0)}). <i>{disclaimer}</i>",
                body,
            )
        )

    if transcript_segments:
        story.append(Paragraph("Transcript", heading))
        for seg in transcript_segments:
            ts = format_timestamp_mmss(seg.get("start"))
            speaker = f"{escape(str(seg['speaker']))}: " if seg.get("speaker") else ""
            story.append(
                Paragraph(f"[{ts}] {speaker}{escape(str(seg.get('text', '')))}", body)
            )

    doc.build(story)
    return buf.getvalue()


def format_transcript_srt(segments: list[dict[str, Any]]) -> str:
    """Export transcript segments in SubRip (.srt) format."""
    blocks: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        start = format_timestamp_srt(float(seg.get("start", 0.0)))
        end = format_timestamp_srt(float(seg.get("end", seg.get("start", 0.0))))
        speaker = f"{seg['speaker']}: " if seg.get("speaker") else ""
        text = str(seg.get("text", "")).strip()
        blocks.append(f"{idx}\n{start} --> {end}\n{speaker}{text}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def format_transcript_vtt(segments: list[dict[str, Any]]) -> str:
    """Export transcript segments in WebVTT (.vtt) format."""
    blocks = ["WEBVTT"]
    for seg in segments:
        start = format_timestamp_vtt(float(seg.get("start", 0.0)))
        end = format_timestamp_vtt(float(seg.get("end", seg.get("start", 0.0))))
        speaker = f"<v {seg['speaker']}>" if seg.get("speaker") else ""
        text = str(seg.get("text", "")).strip()
        blocks.append(f"{start} --> {end}\n{speaker}{text}")
    return "\n\n".join(blocks) + "\n"


def format_transcript_txt(segments: list[dict[str, Any]], full_text: str = "") -> str:
    """Export transcript as readable plain text with timestamps."""
    if not segments:
        return (full_text or "").strip() + "\n"
    lines: list[str] = []
    for seg in segments:
        ts = format_timestamp_mmss(seg.get("start"))
        speaker = f"{seg['speaker']}: " if seg.get("speaker") else ""
        lines.append(f"[{ts}] {speaker}{str(seg.get('text', '')).strip()}")
    return "\n".join(lines) + "\n"


def format_json_bytes(payload: Any) -> bytes:
    """Serialize a dict/list cleanly to UTF-8 JSON bytes."""
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
