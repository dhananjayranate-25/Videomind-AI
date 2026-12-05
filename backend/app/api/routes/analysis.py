from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.transcript_segment import TranscriptSegment
from app.models.user import User
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.schemas.analysis import (
    AIAnalyzeRequest,
    TranscriptResponse,
    TranscriptSegmentResponse,
    TranslateSectionRequest,
    VideoAnalysisResponse,
    VideoChapterResponse,
)
from app.services.ai.pipeline import run_ai_understanding_pipeline, translate_analysis_section

router = APIRouter(prefix="/videos", tags=["AI Understanding & Translation"])


def _get_owned_video(db: Session, video_id: str, owner_id: str) -> Video:
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == owner_id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")
    return video


def _serialize_analysis(
    db: Session,
    analysis: VideoAnalysis,
    summary_lang: Optional[str] = None,
    chapter_lang: Optional[str] = None,
) -> VideoAnalysisResponse:
    s_lang = (summary_lang or analysis.language_settings.get("summary") or analysis.detected_language).lower()
    c_lang = (chapter_lang or analysis.language_settings.get("chapter_notes") or analysis.detected_language).lower()

    summaries = (
        analysis.summaries_by_lang.get(s_lang)
        or analysis.summaries_by_lang.get(analysis.detected_language)
        or {}
    )
    teaching = (
        analysis.teaching_by_lang.get(s_lang)
        or analysis.teaching_by_lang.get(analysis.detected_language)
        or {}
    )

    chapters = (
        db.query(VideoChapter)
        .filter(VideoChapter.video_id == analysis.video_id)
        .order_by(VideoChapter.chapter_index.asc())
        .all()
    )

    chapter_responses: list[VideoChapterResponse] = []
    for ch in chapters:
        translated = (ch.translations or {}).get(c_lang)
        chapter_responses.append(
            VideoChapterResponse(
                id=ch.id,
                chapter_index=ch.chapter_index,
                title=translated["title"] if translated else ch.title,
                chapter_type=ch.chapter_type,
                start_seconds=ch.start_seconds,
                end_seconds=ch.end_seconds,
                start_timestamp=ch.start_timestamp,
                end_timestamp=ch.end_timestamp,
                detailed_explanation=(
                    translated["detailed_explanation"] if translated else ch.detailed_explanation
                ),
                important_points=translated["important_points"] if translated else ch.important_points,
                related_questions=translated["related_questions"] if translated else ch.related_questions,
                related_artifacts=ch.related_artifacts,
                translations=ch.translations,
            )
        )

    return VideoAnalysisResponse(
        id=analysis.id,
        video_id=analysis.video_id,
        detected_language=analysis.detected_language,
        language_settings=analysis.language_settings,
        completeness_status=analysis.completeness_status,
        is_complete=analysis.is_complete,
        total_expected_segments=analysis.total_expected_segments,
        covered_segments=analysis.covered_segments,
        coverage_percent=analysis.coverage_percent,
        coverage_report=analysis.coverage_report,
        summaries=summaries,
        teaching=teaching,
        chapters=chapter_responses,
        preserved_technical_terms=analysis.preserved_technical_terms,
        active_summary_language=s_lang,
        active_chapter_language=c_lang,
        updated_at=analysis.updated_at,
    )


@router.post("/{video_id}/ai-analyze", response_model=VideoAnalysisResponse)
def run_ai_analysis_endpoint(
    video_id: str,
    payload: AIAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoAnalysisResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    lang_settings = payload.language_settings.model_dump() if payload.language_settings else {
        "summary": payload.target_language,
        "transcript": payload.target_language,
        "chapter_notes": payload.target_language,
        "code_explanation": payload.target_language,
        "image_explanation": payload.target_language,
        "chat_answers": payload.target_language,
    }
    analysis = run_ai_understanding_pipeline(
        db=db,
        video=video,
        language_settings=lang_settings,
        force_reprocess=payload.force_reprocess,
    )
    return _serialize_analysis(db, analysis)


@router.get("/{video_id}/analysis", response_model=VideoAnalysisResponse)
def get_video_analysis(
    video_id: str,
    summary_lang: Optional[str] = Query(default=None),
    chapter_lang: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoAnalysisResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if not analysis:
        analysis = run_ai_understanding_pipeline(db, video)

    # Auto-translate summary only if missing/stale; avoid blocking initial page load with heavy chapter/teaching calls
    if summary_lang and summary_lang != analysis.detected_language:
        from app.services.ai.translator import needs_retranslation

        cached_sum = (analysis.summaries_by_lang or {}).get(summary_lang) or {}
        if (
            not cached_sum
            or needs_retranslation(cached_sum.get("quick_summary", ""), summary_lang)
            or needs_retranslation(cached_sum.get("complete_summary", ""), summary_lang)
        ):
            analysis = translate_analysis_section(db, video, section="summary", target_language=summary_lang)

    return _serialize_analysis(db, analysis, summary_lang=summary_lang, chapter_lang=chapter_lang)


@router.get("/{video_id}/transcript", response_model=TranscriptResponse)
def get_video_transcript(
    video_id: str,
    lang: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if not analysis:
        analysis = run_ai_understanding_pipeline(db, video)

    target_lang = (lang or analysis.language_settings.get("transcript") or analysis.detected_language).lower()
    if target_lang != analysis.detected_language:
        translate_analysis_section(db, video, section="transcript", target_language=target_lang)

    rows = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.video_id == video.id)
        .order_by(TranscriptSegment.utterance_index.asc())
        .all()
    )

    seg_responses: list[TranscriptSegmentResponse] = []
    orig_lines: list[str] = []
    trans_lines: list[str] = []
    unclear_count = 0
    for row in rows:
        if row.is_unclear:
            unclear_count += 1
        t_text = (row.translated_texts or {}).get(target_lang) or row.original_text
        orig_lines.append(f"[{row.start_timestamp}] {row.speaker_label}: {row.original_text}")
        trans_lines.append(f"[{row.start_timestamp}] {row.speaker_label}: {t_text}")
        seg_responses.append(
            TranscriptSegmentResponse(
                id=row.id,
                segment_index=row.segment_index,
                utterance_index=row.utterance_index,
                start_seconds=row.start_seconds,
                end_seconds=row.end_seconds,
                start_timestamp=row.start_timestamp,
                end_timestamp=row.end_timestamp,
                speaker_label=row.speaker_label,
                original_language=row.original_language,
                original_text=row.original_text,
                translated_text=t_text,
                translated_texts=row.translated_texts,
                is_unclear=row.is_unclear,
                confidence=row.confidence,
                technical_terms=row.technical_terms,
            )
        )

    return TranscriptResponse(
        video_id=video.id,
        original_language=analysis.detected_language,
        target_language=target_lang,
        total_utterances=len(seg_responses),
        coverage_percent=analysis.coverage_percent,
        unclear_count=unclear_count,
        segments=seg_responses,
        full_original_transcript="\n".join(orig_lines),
        full_translated_transcript="\n".join(trans_lines),
    )


@router.post("/{video_id}/translate", response_model=VideoAnalysisResponse)
def translate_video_section(
    video_id: str,
    payload: TranslateSectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoAnalysisResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    analysis = translate_analysis_section(
        db=db,
        video=video,
        section=payload.section,
        target_language=payload.target_language,
    )
    return _serialize_analysis(db, analysis)
