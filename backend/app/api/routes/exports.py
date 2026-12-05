import io
import zipfile
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.extracted_code_block import ExtractedCodeBlock
from app.models.extracted_visual import ExtractedVisual
from app.models.transcript_segment import TranscriptSegment
from app.models.user import User
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.services.ai.pipeline import run_ai_understanding_pipeline, translate_analysis_section
from app.services.export.docx_generator import build_video_docx_bytes
from app.services.export.pdf_generator import build_video_pdf_bytes

router = APIRouter(prefix="/videos", tags=["Document Exports"])

EXT_MAP = {
    "python": "py",
    "python (ml/dl)": "py",
    "python (genai/agentic)": "py",
    "javascript": "js",
    "typescript": "ts",
    "react": "tsx",
    "java": "java",
    "cpp": "cpp",
    "c": "c",
    "sql": "sql",
    "php": "php",
    "html": "html",
    "css": "css",
}


def _load_export_context(
    db: Session,
    video_id: str,
    owner_id: str,
    target_lang: Optional[str] = None,
    include_sections: Optional[list[str]] = None,
):
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == owner_id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if not analysis:
        analysis = run_ai_understanding_pipeline(db, video)

    if target_lang:
        tgt = target_lang.lower().split("-")[0]
        if tgt != analysis.detected_language:
            if not include_sections:
                translate_analysis_section(db, video, section="all", target_language=tgt)
            else:
                inc = set(include_sections)
                if inc & {"summary", "summaries", "overview", "conclusion"}:
                    translate_analysis_section(db, video, section="summary", target_language=tgt)
                if "chapters" in inc:
                    translate_analysis_section(db, video, section="chapter_notes", target_language=tgt)
                if "teaching_style" in inc:
                    translate_analysis_section(db, video, section="teaching_style", target_language=tgt)
                if "transcript" in inc:
                    translate_analysis_section(db, video, section="transcript", target_language=tgt)
            db.refresh(analysis)
    chapters = (
        db.query(VideoChapter)
        .filter(VideoChapter.video_id == video.id)
        .order_by(VideoChapter.chapter_index.asc())
        .all()
    )
    transcript = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.video_id == video.id)
        .order_by(TranscriptSegment.utterance_index.asc())
        .all()
    )
    code_blocks = (
        db.query(ExtractedCodeBlock)
        .filter(ExtractedCodeBlock.video_id == video.id)
        .order_by(ExtractedCodeBlock.block_index.asc())
        .all()
    )
    visuals = (
        db.query(ExtractedVisual)
        .filter(ExtractedVisual.video_id == video.id)
        .order_by(ExtractedVisual.figure_number.asc())
        .all()
    )
    return video, analysis, chapters, transcript, code_blocks, visuals


def _safe_slug(title: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in title)[:60]


@router.get("/{video_id}/export/docx")
def export_docx(
    video_id: str,
    lang: str = Query(default="en"),
    sections: Optional[str] = Query(default=None, description="Comma-separated sections for custom document"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    include_list = [s.strip() for s in sections.split(",") if s.strip()] if sections else None
    video, analysis, chapters, transcript, code_blocks, visuals = _load_export_context(
        db, video_id, current_user.id, target_lang=lang, include_sections=include_list
    )
    content = build_video_docx_bytes(
        video=video,
        analysis=analysis,
        chapters=chapters,
        code_blocks=code_blocks,
        visuals=visuals,
        target_language=lang,
        transcript_segments=transcript,
        include_sections=include_list,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="VideoMind_{_safe_slug(video.title)}_{lang}.docx"'},
    )


@router.get("/{video_id}/export/pdf")
def export_pdf(
    video_id: str,
    lang: str = Query(default="en"),
    sections: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    include_list = [s.strip() for s in sections.split(",") if s.strip()] if sections else None
    video, analysis, chapters, transcript, code_blocks, visuals = _load_export_context(
        db, video_id, current_user.id, target_lang=lang, include_sections=include_list
    )
    content = build_video_pdf_bytes(
        video=video,
        analysis=analysis,
        chapters=chapters,
        code_blocks=code_blocks,
        visuals=visuals,
        target_language=lang,
        transcript_segments=transcript,
        include_sections=include_list,
    )
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="VideoMind_{_safe_slug(video.title)}_{lang}.pdf"'},
    )


@router.get("/{video_id}/export/transcript")
def export_transcript(
    video_id: str,
    lang: str = Query(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video, _a, _c, transcript, _cb, _v = _load_export_context(
        db, video_id, current_user.id, target_lang=lang, include_sections=["transcript"]
    )
    lines = []
    for seg in transcript:
        t_txt = (seg.translated_texts or {}).get(lang) or seg.original_text
        lines.append(f"[{seg.start_timestamp} -> {seg.end_timestamp}] {seg.speaker_label}: {seg.original_text}")
        if t_txt != seg.original_text:
            lines.append(f"   ({lang.upper()}): {t_txt}")
    return Response(
        content="\n".join(lines).encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Transcript_{_safe_slug(video.title)}_{lang}.txt"'},
    )


@router.get("/{video_id}/export/code")
def export_code_bundle(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video, _a, _c, _t, code_blocks, _v = _load_export_context(db, video_id, current_user.id)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for block in code_blocks:
            ext = EXT_MAP.get(block.programming_language.lower(), "txt")
            fname = f"code_{block.block_index + 1:02d}_{block.video_timestamp.replace(':', '-')}.{ext}"
            zf.writestr(fname, block.original_code)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="Code_{_safe_slug(video.title)}.zip"'},
    )


@router.get("/{video_id}/export/summary")
def export_summary(
    video_id: str,
    lang: str = Query(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video, analysis, _c, _t, _cb, _v = _load_export_context(
        db, video_id, current_user.id, target_lang=lang, include_sections=["summary"]
    )
    summaries = {}
    if analysis:
        summaries = (
            (analysis.summaries_by_lang or {}).get(lang)
            or (analysis.summaries_by_lang or {}).get(analysis.detected_language)
            or {}
        )
    md = (
        f"# {video.title} — Summaries ({lang.upper()})\n\n"
        f"## Quick Summary\n{summaries.get('quick_summary', '')}\n\n"
        f"## Detailed Summary\n{summaries.get('detailed_summary', '')}\n\n"
        f"## Complete Chronological Summary\n{summaries.get('complete_summary', '')}\n"
    )
    return Response(
        content=md.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Summary_{_safe_slug(video.title)}_{lang}.md"'},
    )


@router.get("/{video_id}/export/chapters")
def export_chapters(
    video_id: str,
    lang: str = Query(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video, _a, chapters, _t, _cb, _v = _load_export_context(
        db, video_id, current_user.id, target_lang=lang, include_sections=["chapters"]
    )
    parts = [f"# {video.title} — Chapter Notes ({lang.upper()})\n"]
    for ch in chapters:
        tr = (ch.translations or {}).get(lang)
        title = tr["title"] if tr else ch.title
        expl = tr["detailed_explanation"] if tr else ch.detailed_explanation
        parts.append(f"## Chapter {ch.chapter_index + 1}: {title} [{ch.start_timestamp} – {ch.end_timestamp}]\n{expl}\n")
    return Response(
        content="\n".join(parts).encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Chapters_{_safe_slug(video.title)}_{lang}.md"'},
    )


@router.get("/{video_id}/export/visuals")
def export_visual_notes(
    video_id: str,
    lang: str = Query(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video, _a, _c, _t, _cb, visuals = _load_export_context(
        db, video_id, current_user.id, target_lang=lang, include_sections=["visuals"]
    )
    parts = [f"# {video.title} — Visual Notes ({lang.upper()})\n"]
    for vis in visuals:
        expl = (vis.translations or {}).get(lang) or vis.explanation_data or {}
        parts.append(
            f"## Figure {vis.figure_number}: {expl.get('image_title', vis.title)} [{vis.timestamp_formatted}]\n"
            f"- Category: {vis.visual_category}\n"
            f"- Description: {expl.get('image_description', '')}\n"
            f"- Explanation: {expl.get('detailed_explanation', '')}\n"
        )
    return Response(
        content="\n".join(parts).encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Visuals_{_safe_slug(video.title)}_{lang}.md"'},
    )
