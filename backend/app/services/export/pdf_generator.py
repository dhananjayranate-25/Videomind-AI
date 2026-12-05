import io
import re
from pathlib import Path
from typing import Optional

from fpdf import FPDF

from app.models.extracted_code_block import ExtractedCodeBlock
from app.models.extracted_visual import ExtractedVisual
from app.models.transcript_segment import TranscriptSegment
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.services.storage.backend import get_storage_backend
from app.services.video.timestamps import format_timestamp

UNICODE_FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/Nirmala.ttc"),
    Path("C:/Windows/Fonts/Nirmala.ttf"),
    Path("C:/Windows/Fonts/arialuni.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
]


def _safe_text(text: str, unicode_ready: bool) -> str:
    if unicode_ready:
        return text
    return text.encode("latin-1", "replace").decode("latin-1")


def build_video_pdf_bytes(
    video: Video,
    analysis: Optional[VideoAnalysis],
    chapters: list[VideoChapter],
    code_blocks: list[ExtractedCodeBlock],
    visuals: list[ExtractedVisual],
    target_language: str = "en",
    transcript_segments: Optional[list[TranscriptSegment]] = None,
    include_sections: Optional[list[str]] = None,
) -> bytes:
    """Generate a clean, structured PDF document with Unicode support, code blocks, and embedded images."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    font_family = "Helvetica"
    unicode_ready = False
    for candidate in UNICODE_FONT_CANDIDATES:
        if candidate.exists():
            try:
                pdf.add_font("VMUnicode", "", str(candidate))
                font_family = "VMUnicode"
                unicode_ready = True
                try:
                    pdf.set_text_shaping(True)
                except Exception:
                    pass
                break
            except Exception:
                continue

    lang = (target_language or "en").lower().split("-")[0]
    selected = set(
        include_sections
        or ["overview", "summaries", "chapters", "teaching_style", "transcript", "code", "visuals", "interview", "conclusion"]
    )
    storage = get_storage_backend()

    def _write_block(text: str, line_height: float = 6) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, line_height, _safe_text(text, unicode_ready))

    def _write_paragraphs(text: str, max_chars: int = 320, line_height: float = 6) -> None:
        for block in str(text or "").split("\n\n"):
            clean_b = block.strip()
            if not clean_b:
                continue
            chunks: list[str] = []
            if len(clean_b) <= max_chars:
                chunks.append(clean_b)
            else:
                sentences = re.split(r"(?<=[.!?।])\s+", clean_b)
                cur = ""
                cnt = 0
                for s in sentences:
                    if cur and (cnt >= 2 or len(cur) + len(s) > max_chars):
                        chunks.append(cur.strip())
                        cur, cnt = s, 1
                    else:
                        cur = f"{cur} {s}".strip() if cur else s
                        cnt += 1
                if cur.strip():
                    chunks.append(cur.strip())
            for chunk in chunks:
                _write_block(chunk, line_height)
                pdf.ln(3)

    pdf.add_page()
    pdf.set_font(font_family, size=18)
    _write_block(f"VideoMind AI - {video.title}", 10)
    pdf.set_font(font_family, size=10)
    _write_block(
        f"Don't Watch the Entire Video. Learn Everything That Matters.\n"
        f"Channel: {video.channel_name or 'Authorized Upload'} | "
        f"Duration: {format_timestamp(video.duration_seconds)} | Language: {lang.upper()}",
        6,
    )
    pdf.ln(4)

    summaries = {}
    if analysis:
        summaries = (
            (analysis.summaries_by_lang or {}).get(lang)
            or (analysis.summaries_by_lang or {}).get(analysis.detected_language)
            or {}
        )

    if ("overview" in selected or "summaries" in selected) and summaries:
        pdf.set_font(font_family, size=14)
        pdf.set_x(pdf.l_margin)
        pdf.cell(0, 8, "Summaries", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_family, size=10)
        for key in ("quick_summary", "detailed_summary", "complete_summary"):
            if summaries.get(key):
                _write_block(f"{key.replace('_', ' ').title()}:", 6)
                _write_paragraphs(str(summaries[key]), max_chars=320, line_height=6)
                pdf.ln(2)

    if "chapters" in selected and chapters:
        pdf.set_font(font_family, size=14)
        pdf.set_x(pdf.l_margin)
        pdf.cell(0, 8, "Chapters", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_family, size=10)
        for ch in chapters:
            tr = (ch.translations or {}).get(lang)
            title = tr["title"] if tr else ch.title
            expl = tr["detailed_explanation"] if tr else ch.detailed_explanation
            _write_block(f"Chapter {ch.chapter_index + 1}: {title} [{ch.start_timestamp}]", 6)
            _write_paragraphs(str(expl), max_chars=320, line_height=6)
            pdf.ln(2)

    if "code" in selected and code_blocks:
        pdf.set_font(font_family, size=14)
        pdf.set_x(pdf.l_margin)
        pdf.cell(0, 8, "Extracted Programming Code", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_family, size=10)
        for block in code_blocks:
            expl = (block.translations or {}).get(lang) or block.explanation_data or {}
            _write_block(
                f"{block.topic_name} [{block.video_timestamp}] ({block.programming_language})\n"
                f"{block.original_code}\n"
                f"Explanation: {expl.get('detailed_explanation', '')}",
                6,
            )
            pdf.ln(3)

    if "visuals" in selected and visuals:
        pdf.set_font(font_family, size=14)
        pdf.set_x(pdf.l_margin)
        pdf.cell(0, 8, "Visual Figures & Diagrams", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_family, size=10)
        for vis in visuals:
            expl = (vis.translations or {}).get(lang) or vis.explanation_data or {}
            _write_block(
                f"Figure {vis.figure_number}: {expl.get('image_title', vis.title)} [{vis.timestamp_formatted}]\n"
                f"{expl.get('detailed_explanation', '')}",
                6,
            )
            if storage.exists(vis.image_storage_key):
                try:
                    img_bytes = storage.read_bytes(vis.image_storage_key)
                    pdf.image(io.BytesIO(img_bytes), w=140)
                except Exception:
                    pass
            pdf.ln(3)

    if "transcript" in selected and transcript_segments:
        pdf.set_font(font_family, size=14)
        pdf.set_x(pdf.l_margin)
        pdf.cell(0, 8, "Full Transcript", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_family, size=9)
        for seg in transcript_segments:
            t_txt = (seg.translated_texts or {}).get(lang) or seg.original_text
            _write_block(f"[{seg.start_timestamp}] {seg.speaker_label}: {t_txt}", 5)

    raw = pdf.output()
    return bytes(raw)
