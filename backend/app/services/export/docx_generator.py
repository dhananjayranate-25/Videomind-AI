import io
import re
from typing import Any, Optional

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from app.models.extracted_code_block import ExtractedCodeBlock
from app.models.extracted_visual import ExtractedVisual
from app.models.transcript_segment import TranscriptSegment
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.services.storage.backend import get_storage_backend
from app.services.video.timestamps import format_timestamp

ALL_DOCX_SECTIONS = [
    "overview",
    "summaries",
    "chapters",
    "teaching_style",
    "transcript",
    "code",
    "visuals",
    "interview",
    "conclusion",
]


def _add_page_number_to_footer(doc: Document) -> None:
    for section in doc.sections:
        footer = section.footer
        p = footer.paragraphs[0]
        p.alignment = 1  # Center
        run = p.add_run("VideoMind AI — Page ")
        run.font.size = Pt(9)
        fld_char1 = OxmlElement("w:fldChar")
        fld_char1.set(qn("w:fldCharType"), "begin")
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = "PAGE"
        fld_char2 = OxmlElement("w:fldChar")
        fld_char2.set(qn("w:fldCharType"), "end")
        r = p.add_run()
        r._r.append(fld_char1)
        r._r.append(instr)
        r._r.append(fld_char2)


def _add_formatted_paragraphs(doc: Document, text: Any, max_chars: int = 380) -> None:
    """Split long text blocks into readable, well-spaced DOCX paragraphs."""
    clean = str(text or "").strip()
    if not clean:
        return
    for block in clean.split("\n\n"):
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
                if cur and (cnt >= 3 or len(cur) + len(s) > max_chars):
                    chunks.append(cur.strip())
                    cur, cnt = s, 1
                else:
                    cur = f"{cur} {s}".strip() if cur else s
                    cnt += 1
            if cur.strip():
                chunks.append(cur.strip())
        for chunk in chunks:
            p = doc.add_paragraph(chunk)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.15


def build_video_docx_bytes(
    video: Video,
    analysis: Optional[VideoAnalysis],
    chapters: list[VideoChapter],
    code_blocks: list[ExtractedCodeBlock],
    visuals: list[ExtractedVisual],
    target_language: str = "en",
    transcript_segments: Optional[list[TranscriptSegment]] = None,
    include_sections: Optional[list[str]] = None,
) -> bytes:
    """
    Generate a complete, formatted Microsoft Word (.docx) document supporting
    Complete Document or Custom Section Selection, Unicode text (Marathi/Hindi/English),
    page numbers, tables, code formatting, and embedded screenshots/figures.
    """
    doc = Document()
    storage = get_storage_backend()
    lang = (target_language or "en").lower().split("-")[0]
    selected = set(include_sections or ALL_DOCX_SECTIONS)
    if "summary" in selected:
        selected.add("summaries")

    # Unicode-friendly base style
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Nirmala UI"
    normal_style.font.size = Pt(10.5)
    _add_page_number_to_footer(doc)

    # Cover / Metadata
    doc.add_heading(f"VideoMind AI — {video.title}", level=0)
    doc.add_paragraph("Don't Watch the Entire Video. Learn Everything That Matters.")

    meta_table = doc.add_table(rows=5, cols=2)
    meta_table.style = "Table Grid"
    meta_rows = [
        ("Channel / Source", video.channel_name or video.source_type),
        ("Duration", format_timestamp(video.duration_seconds)),
        ("Original Language", (video.original_language or "auto").upper()),
        ("Output Language", lang.upper()),
        ("Coverage", f"{analysis.coverage_percent:.1f}% ({analysis.completeness_status})" if analysis else "N/A"),
    ]
    for r_idx, (k, v) in enumerate(meta_rows):
        meta_table.rows[r_idx].cells[0].text = k
        meta_table.rows[r_idx].cells[1].text = str(v)

    doc.add_paragraph("")
    doc.add_heading("Table of Contents", level=1)
    for sec in ALL_DOCX_SECTIONS:
        if sec in selected:
            doc.add_paragraph(sec.replace("_", " ").title(), style="List Bullet")

    summaries: dict[str, Any] = {}
    teaching: dict[str, Any] = {}
    if analysis:
        summaries = (
            (analysis.summaries_by_lang or {}).get(lang)
            or (analysis.summaries_by_lang or {}).get(analysis.detected_language)
            or {}
        )
        teaching = (
            (analysis.teaching_by_lang or {}).get(lang)
            or (analysis.teaching_by_lang or {}).get(analysis.detected_language)
            or {}
        )

    if "overview" in selected or "summaries" in selected:
        doc.add_page_break()
        doc.add_heading("Video Summaries & Key Concepts", level=1)
        if summaries.get("quick_summary"):
            doc.add_heading("Quick Summary", level=2)
            _add_formatted_paragraphs(doc, summaries["quick_summary"])
        if summaries.get("detailed_summary"):
            doc.add_heading("Detailed Summary", level=2)
            _add_formatted_paragraphs(doc, summaries["detailed_summary"])
        if summaries.get("complete_summary"):
            doc.add_heading("Complete Chronological Summary", level=2)
            _add_formatted_paragraphs(doc, summaries["complete_summary"])
        imp = summaries.get("important_points") or {}
        if imp.get("definitions"):
            doc.add_heading("Important Definitions", level=2)
            for d in imp["definitions"]:
                doc.add_paragraph(str(d), style="List Bullet")

    if "chapters" in selected and chapters:
        doc.add_page_break()
        doc.add_heading("Chapter-wise Summary & Notes", level=1)
        for ch in chapters:
            tr = (ch.translations or {}).get(lang)
            title = tr["title"] if tr else ch.title
            expl = tr["detailed_explanation"] if tr else ch.detailed_explanation
            doc.add_heading(
                f"Chapter {ch.chapter_index + 1}: {title} ({ch.start_timestamp} – {ch.end_timestamp})",
                level=2,
            )
            _add_formatted_paragraphs(doc, expl)

    if "teaching_style" in selected and teaching.get("topics"):
        doc.add_page_break()
        doc.add_heading("Instructor Teaching Style Explanation", level=1)
        for topic in teaching["topics"]:
            doc.add_heading(
                f"Topic {topic.get('topic_index', 0) + 1}: {topic.get('topic_title', '')} [{topic.get('start_timestamp', '')}]",
                level=2,
            )
            doc.add_paragraph(f"Introduced: {topic.get('what_teacher_introduced', '')}")
            doc.add_paragraph(f"Why Introduced: {topic.get('why_teacher_introduced', '')}")
            doc.add_paragraph(f"Instructor's Original Explanation: {topic.get('instructor_original_explanation', '')}")
            doc.add_paragraph(f"AI Additional Explanation: {topic.get('ai_additional_explanation', '')}")
            doc.add_paragraph(f"AI Simplified Example: {topic.get('ai_simplified_example', '')}")

    if "transcript" in selected and transcript_segments:
        doc.add_page_break()
        doc.add_heading("Full Word-to-Word Transcript", level=1)
        for seg in transcript_segments:
            t_text = (seg.translated_texts or {}).get(lang) or seg.original_text
            doc.add_paragraph(f"[{seg.start_timestamp}] {seg.speaker_label}: {seg.original_text}")
            if t_text != seg.original_text:
                doc.add_paragraph(f"   ({lang.upper()}): {t_text}")

    if "code" in selected and code_blocks:
        doc.add_page_break()
        doc.add_heading("Programming Code Extractions & Explanations", level=1)
        for block in code_blocks:
            expl = (block.translations or {}).get(lang) or block.explanation_data or {}
            doc.add_heading(f"{block.topic_name} [{block.video_timestamp}] ({block.programming_language})", level=2)

            if block.screenshot_storage_key and storage.exists(block.screenshot_storage_key):
                try:
                    img_bytes = storage.read_bytes(block.screenshot_storage_key)
                    doc.add_picture(io.BytesIO(img_bytes), width=Inches(5.5))
                    doc.add_paragraph(f"Screenshot: {block.topic_name} ({block.video_timestamp})")
                except Exception:
                    pass

            doc.add_paragraph("Original Code:", style="Heading 3")
            code_p = doc.add_paragraph()
            code_run = code_p.add_run(block.original_code)
            code_run.font.name = "Consolas"
            code_run.font.size = Pt(9.5)

            if block.ai_corrected_code and block.ai_corrected_code != block.original_code:
                doc.add_paragraph("AI Corrected Code:", style="Heading 3")
                corr_p = doc.add_paragraph()
                corr_run = corr_p.add_run(block.ai_corrected_code)
                corr_run.font.name = "Consolas"
                corr_run.font.size = Pt(9.5)

            doc.add_paragraph(f"Instructor's Explanation: {expl.get('instructors_explanation', '')}")
            doc.add_paragraph(f"Translated Explanation ({lang.upper()}): {expl.get('detailed_explanation', '')}")

            for line_item in expl.get("line_by_line_explanation") or []:
                doc.add_paragraph(
                    f"Line {line_item.get('line_number')}: {line_item.get('code_line')} — {line_item.get('explanation')}",
                    style="List Bullet",
                )

            io_info: dict[str, Any] = expl.get("input_output") or {}
            doc.add_paragraph(f"Code Output: {io_info.get('output', 'N/A')}")
            doc.add_paragraph(f"Practical Example: {expl.get('practical_example', 'N/A')}")

    if "visuals" in selected and visuals:
        doc.add_page_break()
        doc.add_heading("Visual Figures, Slides & Diagrams", level=1)
        for vis in visuals:
            expl = (vis.translations or {}).get(lang) or vis.explanation_data or {}
            doc.add_heading(
                f"Figure {vis.figure_number}: {expl.get('image_title', vis.title)} [{vis.timestamp_formatted}]",
                level=2,
            )
            if storage.exists(vis.image_storage_key):
                try:
                    img_bytes = storage.read_bytes(vis.image_storage_key)
                    doc.add_picture(io.BytesIO(img_bytes), width=Inches(5.5))
                except Exception:
                    pass
            doc.add_paragraph(f"Caption: Figure {vis.figure_number} — {vis.visual_category} at {vis.timestamp_formatted}")
            doc.add_paragraph(f"Image Description: {expl.get('image_description', '')}")
            doc.add_paragraph(f"Detailed Explanation: {expl.get('detailed_explanation', '')}")
            for comp in expl.get("component_wise_explanation") or []:
                doc.add_paragraph(f"{comp.get('component')}: {comp.get('explanation')}", style="List Bullet")
            doc.add_paragraph(f"Instructor's Related Explanation: {expl.get('instructors_explanation', '')}")

    if "interview" in selected and summaries.get("interview_preparation"):
        doc.add_page_break()
        doc.add_heading("Interview Questions & Answers", level=1)
        for idx, qa in enumerate(summaries["interview_preparation"], start=1):
            doc.add_paragraph(f"Q{idx} [{qa.get('timestamp', '')}]: {qa.get('question', '')}", style="Heading 3")
            doc.add_paragraph(f"Answer: {qa.get('answer', '')}")

    if "conclusion" in selected:
        doc.add_heading("Final Conclusion", level=1)
        conclusions = (summaries.get("important_points") or {}).get("conclusions") or []
        if conclusions:
            for c in conclusions:
                doc.add_paragraph(str(c), style="List Bullet")
        else:
            doc.add_paragraph(f"Completed full analysis of '{video.title}' in {lang.upper()}.")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
