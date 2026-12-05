import tempfile
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.extracted_code_block import ExtractedCodeBlock
from app.models.extracted_visual import ExtractedVisual
from app.models.generated_file import GeneratedFile
from app.models.transcript_segment import TranscriptSegment
from app.models.user import User
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.models.video_segment import VideoSegment
from app.schemas.code_visual import (
    CodeAndVisualsSummaryResponse,
    CodeVisualAnalyzeRequest,
    ExtractedCodeBlockResponse,
    ExtractedVisualResponse,
)
from app.services.ai.pipeline import run_ai_understanding_pipeline
from app.services.ai.translator import translate_structured_dict
from app.services.code.detector_and_explainer import extract_code_blocks_from_sources
from app.services.export.docx_generator import build_video_docx_bytes
from app.services.frames.visual_analyzer import extract_and_explain_visuals
from app.services.storage.backend import get_storage_backend

router = APIRouter(prefix="/videos", tags=["Code & Visual Extraction"])


def _get_owned_video(db: Session, video_id: str, owner_id: str) -> Video:
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == owner_id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")
    return video


def _collect_frame_records(db: Session, video_id: str, work_dir: Path) -> list[dict[str, Any]]:
    storage = get_storage_backend()
    segments = (
        db.query(VideoSegment)
        .filter(VideoSegment.video_id == video_id)
        .order_by(VideoSegment.segment_index.asc())
        .all()
    )
    frame_files = (
        db.query(GeneratedFile)
        .filter(GeneratedFile.video_id == video_id, GeneratedFile.file_type == "extracted_frame")
        .all()
    )
    file_by_key = {f.storage_key: f.id for f in frame_files}

    records: list[dict[str, Any]] = []
    for seg in segments:
        for ft in seg.frame_timestamps or []:
            key = ft.get("storage_key")
            if not key:
                continue
            local_path: Optional[Path] = None
            try:
                local_path = storage.get_local_path(key, destination_dir=work_dir)
            except Exception:
                local_path = None
            records.append(
                {
                    "storage_key": key,
                    "file_id": file_by_key.get(key),
                    "timestamp_seconds": float(ft.get("timestamp_seconds", seg.start_time_seconds)),
                    "timestamp_formatted": ft.get("timestamp_formatted", seg.start_timestamp),
                    "local_path": str(local_path) if local_path else None,
                }
            )
    return records


def _run_code_and_visual_pipeline(
    db: Session,
    video: Video,
    payload: CodeVisualAnalyzeRequest,
) -> tuple[list[ExtractedCodeBlock], list[ExtractedVisual]]:
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if not analysis:
        analysis = run_ai_understanding_pipeline(db, video)

    utterance_rows = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.video_id == video.id)
        .order_by(TranscriptSegment.utterance_index.asc())
        .all()
    )
    utterances = [
        {
            "segment_index": u.segment_index,
            "start_seconds": u.start_seconds,
            "end_seconds": u.end_seconds,
            "start_timestamp": u.start_timestamp,
            "original_text": u.original_text,
        }
        for u in utterance_rows
    ]

    chapter_rows = (
        db.query(VideoChapter)
        .filter(VideoChapter.video_id == video.id)
        .order_by(VideoChapter.chapter_index.asc())
        .all()
    )
    chapters = [
        {
            "chapter_index": c.chapter_index,
            "title": c.title,
            "start_seconds": c.start_seconds,
            "end_seconds": c.end_seconds,
            "start_timestamp": c.start_timestamp,
        }
        for c in chapter_rows
    ]

    with tempfile.TemporaryDirectory(prefix=f"videomind_cv_{video.id}_") as tmp_str:
        frame_records = _collect_frame_records(db, video.id, Path(tmp_str))

        code_dicts = extract_code_blocks_from_sources(
            transcript_utterances=utterances,
            chapters=chapters,
            frame_records=frame_records,
            source_code_snippet=payload.source_code_snippet,
            code_language_override=payload.code_language_override,
            target_language=payload.target_language,
        )

        visual_dicts = extract_and_explain_visuals(
            frame_records=frame_records,
            transcript_utterances=utterances,
            chapters=chapters,
            options=payload.image_options.model_dump(),
            target_language=payload.target_language,
        )

    db.query(ExtractedCodeBlock).filter(ExtractedCodeBlock.video_id == video.id).delete()
    saved_code: list[ExtractedCodeBlock] = []
    for item in code_dicts:
        row = ExtractedCodeBlock(
            video_id=video.id,
            block_index=item["block_index"],
            programming_language=item["programming_language"],
            topic_name=item["topic_name"],
            source_method=item["source_method"],
            start_seconds=item["start_seconds"],
            video_timestamp=item["video_timestamp"],
            chapter_index=item["chapter_index"],
            screenshot_storage_key=item["screenshot_storage_key"],
            screenshot_file_id=item["screenshot_file_id"],
            is_ocr_uncertain=item["is_ocr_uncertain"],
            original_code=item["original_code"],
            ai_reconstructed_code=item["ai_reconstructed_code"],
            ai_corrected_code=item["ai_corrected_code"],
            code_diff=item["code_diff"],
            final_working_code=item["final_working_code"],
            explanation_data=item["explanation_data"],
            translations=item["translations"],
        )
        db.add(row)
        saved_code.append(row)

    db.query(ExtractedVisual).filter(ExtractedVisual.video_id == video.id).delete()
    saved_visuals: list[ExtractedVisual] = []
    for v_item in visual_dicts:
        v_row = ExtractedVisual(
            video_id=video.id,
            figure_number=v_item["figure_number"],
            title=v_item["title"],
            visual_category=v_item["visual_category"],
            timestamp_seconds=v_item["timestamp_seconds"],
            timestamp_formatted=v_item["timestamp_formatted"],
            chapter_index=v_item["chapter_index"],
            topic_name=v_item["topic_name"],
            image_storage_key=v_item["image_storage_key"],
            image_file_id=v_item["image_file_id"],
            perceptual_hash=v_item["perceptual_hash"],
            ocr_text=v_item["ocr_text"],
            explanation_enabled=v_item["explanation_enabled"],
            explanation_data=v_item["explanation_data"],
            translations=v_item["translations"],
        )
        db.add(v_row)
        saved_visuals.append(v_row)

    db.commit()
    for r in saved_code:
        db.refresh(r)
    for v in saved_visuals:
        db.refresh(v)
    return saved_code, saved_visuals


def _serialize_code_and_visuals(
    video_id: str,
    code_blocks: list[ExtractedCodeBlock],
    visuals: list[ExtractedVisual],
    code_lang: str,
    image_lang: str,
) -> CodeAndVisualsSummaryResponse:
    code_resp = [
        ExtractedCodeBlockResponse(
            id=b.id,
            block_index=b.block_index,
            programming_language=b.programming_language,
            topic_name=b.topic_name,
            source_method=b.source_method,
            start_seconds=b.start_seconds,
            video_timestamp=b.video_timestamp,
            chapter_index=b.chapter_index,
            screenshot_storage_key=b.screenshot_storage_key,
            screenshot_download_url=(
                f"/api/v1/files/{b.screenshot_file_id}/download" if b.screenshot_file_id else None
            ),
            is_ocr_uncertain=b.is_ocr_uncertain,
            original_code=b.original_code,
            ai_reconstructed_code=b.ai_reconstructed_code,
            ai_corrected_code=b.ai_corrected_code,
            code_diff=b.code_diff,
            final_working_code=b.final_working_code,
            explanation=(b.translations or {}).get(code_lang) or b.explanation_data,
            active_language=code_lang,
            created_at=b.created_at,
        )
        for b in code_blocks
    ]
    vis_resp = [
        ExtractedVisualResponse(
            id=v.id,
            figure_number=v.figure_number,
            title=v.title,
            visual_category=v.visual_category,
            timestamp_seconds=v.timestamp_seconds,
            timestamp_formatted=v.timestamp_formatted,
            chapter_index=v.chapter_index,
            topic_name=v.topic_name,
            image_storage_key=v.image_storage_key,
            image_download_url=(
                f"/api/v1/files/{v.image_file_id}/download" if v.image_file_id else None
            ),
            ocr_text=v.ocr_text,
            explanation_enabled=v.explanation_enabled,
            explanation=(v.translations or {}).get(image_lang) or v.explanation_data,
            active_language=image_lang,
            created_at=v.created_at,
        )
        for v in visuals
    ]
    return CodeAndVisualsSummaryResponse(
        video_id=video_id,
        code_blocks=code_resp,
        visuals=vis_resp,
        active_code_language=code_lang,
        active_image_language=image_lang,
    )


@router.post("/{video_id}/code-visuals/analyze", response_model=CodeAndVisualsSummaryResponse)
def analyze_code_and_visuals_endpoint(
    video_id: str,
    payload: CodeVisualAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CodeAndVisualsSummaryResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    code_blocks, visuals = _run_code_and_visual_pipeline(db, video, payload)
    tgt = payload.target_language.lower().split("-")[0]
    return _serialize_code_and_visuals(video.id, code_blocks, visuals, tgt, tgt)


@router.get("/{video_id}/code-visuals", response_model=CodeAndVisualsSummaryResponse)
def get_code_and_visuals(
    video_id: str,
    code_lang: str = Query(default="en"),
    image_lang: str = Query(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CodeAndVisualsSummaryResponse:
    video = _get_owned_video(db, video_id, current_user.id)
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

    if not code_blocks and not visuals:
        code_blocks, visuals = _run_code_and_visual_pipeline(
            db, video, CodeVisualAnalyzeRequest(target_language=code_lang)
        )

    c_lang = code_lang.lower().split("-")[0]
    i_lang = image_lang.lower().split("-")[0]

    dirty = False
    if c_lang != "en":
        for b in code_blocks:
            if c_lang not in (b.translations or {}):
                t_map = dict(b.translations or {})
                t_map[c_lang] = translate_structured_dict(b.explanation_data, c_lang, "en")
                b.translations = t_map
                dirty = True
    if i_lang != "en":
        for v in visuals:
            if v.explanation_enabled and i_lang not in (v.translations or {}):
                t_map = dict(v.translations or {})
                t_map[i_lang] = translate_structured_dict(v.explanation_data, i_lang, "en")
                v.translations = t_map
                dirty = True
    if dirty:
        db.commit()

    return _serialize_code_and_visuals(video.id, code_blocks, visuals, c_lang, i_lang)


@router.get("/{video_id}/export-docx")
def export_video_docx(
    video_id: str,
    lang: str = Query(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = _get_owned_video(db, video_id, current_user.id)
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    chapters = (
        db.query(VideoChapter)
        .filter(VideoChapter.video_id == video.id)
        .order_by(VideoChapter.chapter_index.asc())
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

    docx_bytes = build_video_docx_bytes(
        video=video,
        analysis=analysis,
        chapters=chapters,
        code_blocks=code_blocks,
        visuals=visuals,
        target_language=lang,
    )
    safe_title = "".join(c if c.isalnum() or c in "-_" else "_" for c in video.title)[:60]
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="VideoMind_{safe_title}_{lang}.docx"',
        },
    )
