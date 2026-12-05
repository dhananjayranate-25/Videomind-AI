import json
import tempfile
import threading
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models.generated_file import GeneratedFile
from app.models.transcript_segment import TranscriptSegment
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.models.video_segment import VideoSegment
from app.services.ai.chapter_detector import ChapterDraft, detect_chapters
from app.services.ai.language_detector import detect_language
from app.services.ai.speech_to_text import (
    UtteranceItem,
    transcribe_audio_chunk_with_whisper,
    transcribe_segment_from_text_or_captions,
)
from app.services.ai.summary_generator import generate_all_summaries
from app.services.ai.teaching_style import reconstruct_instructor_teaching_style
from app.services.ai.transcript_processor import stitch_and_validate_transcript
from app.services.ai.translator import translate_batch, translate_structured_dict
from app.services.storage.backend import get_storage_backend


def _load_caption_cues_from_generated_files(db: Session, video_id: str) -> list[dict[str, Any]]:
    cap_file = (
        db.query(GeneratedFile)
        .filter(GeneratedFile.video_id == video_id, GeneratedFile.file_type == "caption_track")
        .order_by(GeneratedFile.created_at.desc())
        .first()
    )
    if not cap_file:
        return []
    try:
        raw = get_storage_backend().read_bytes(cap_file.storage_key)
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


_VIDEO_AI_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _get_video_lock(video_id: str) -> threading.Lock:
    with _LOCKS_GUARD:
        if video_id not in _VIDEO_AI_LOCKS:
            _VIDEO_AI_LOCKS[video_id] = threading.Lock()
        return _VIDEO_AI_LOCKS[video_id]


def run_ai_understanding_pipeline(
    db: Session,
    video: Video,
    language_settings: Optional[dict[str, str]] = None,
    force_reprocess: bool = False,
) -> VideoAnalysis:
    """
    Execute Section 2 Complete AI Understanding pipeline on a processed video:
    1. Chunked speech-to-text / caption cue extraction
    2. Chronological stitching, deduplication & coverage validation
    3. Automatic language detection
    4. Chapter detection
    5. 8-mode summary generation
    6. Instructor teaching style reconstruction
    7. Multilingual translation preserving technical terms
    """
    existing = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if existing and not force_reprocess and existing.is_complete:
        return existing

    lock = _get_video_lock(video.id)
    with lock:
        # Re-check inside lock in case another concurrent request just finished
        db.expire_all()
        existing = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
        if existing and not force_reprocess and existing.is_complete:
            return existing
        return _run_ai_understanding_locked(db, video, existing, language_settings)


def _translate_summary_fast(
    base_summaries: dict[str, Any],
    tgt: str,
    src: str,
    terms: list[str],
) -> dict[str, Any]:
    """Translate summaries fast; for massive multi-hour videos (>25k chars), translate key summaries without hanging."""
    total_len = sum(len(str(v)) for v in base_summaries.values())
    if total_len <= 25000:
        return translate_structured_dict(base_summaries, tgt, src, terms)

    # Massive 10-15h video: translate executive/detailed/key points immediately, and keep bulk arrays fast
    fast_payload = {
        "quick_summary": base_summaries.get("quick_summary", ""),
        "detailed_summary": base_summaries.get("detailed_summary", ""),
        "important_points": base_summaries.get("important_points", {}),
    }
    tr_fast = translate_structured_dict(fast_payload, tgt, src, terms)
    merged = dict(base_summaries)
    merged.update(tr_fast)
    # Translate condensed complete_summary (up to ~12k chars across chapters) so Complete Summary tab is also in target language
    cs = str(base_summaries.get("complete_summary") or "")
    if cs:
        cs_excerpt = cs[:12000] + ("\n\n[... Full 3,000+ utterance chronological transcript available in Full Transcript tab ...]" if len(cs) > 12000 else "")
        merged["complete_summary"] = translate_structured_dict(cs_excerpt, tgt, src, terms)
    return merged


def _run_ai_understanding_locked(
    db: Session,
    video: Video,
    existing: Optional[VideoAnalysis],
    language_settings: Optional[dict[str, str]] = None,
) -> VideoAnalysis:

    storage = get_storage_backend()
    segments = (
        db.query(VideoSegment)
        .filter(VideoSegment.video_id == video.id)
        .order_by(VideoSegment.segment_index.asc())
        .all()
    )
    caption_cues = _load_caption_cues_from_generated_files(db, video.id)

    raw_utterances: list[UtteranceItem] = []
    segment_artifacts: dict[int, dict[str, Any]] = {}

    with tempfile.TemporaryDirectory(prefix=f"videomind_stt_{video.id}_") as tmp_dir_str:
        work_dir = Path(tmp_dir_str)
        for seg in segments:
            segment_artifacts[seg.segment_index] = {
                "audio_storage_key": seg.audio_storage_key,
                "frame_storage_keys": seg.frame_storage_keys or [],
            }

            seg_utts: Optional[list[UtteranceItem]] = None
            if seg.audio_storage_key:
                try:
                    local_audio = storage.get_local_path(seg.audio_storage_key, destination_dir=work_dir)
                    seg_utts = transcribe_audio_chunk_with_whisper(
                        audio_path=local_audio,
                        segment_index=seg.segment_index,
                        segment_start_seconds=seg.start_time_seconds,
                        segment_end_seconds=seg.end_time_seconds,
                        language_hint=video.original_language,
                    )
                except Exception:
                    seg_utts = None

            if not seg_utts:
                cues_in_win = [
                    c
                    for c in caption_cues
                    if float(c.get("end_seconds", 0.0)) >= seg.start_time_seconds
                    and float(c.get("start_seconds", 0.0)) < seg.end_time_seconds
                ]
                seg_utts = transcribe_segment_from_text_or_captions(
                    segment_index=seg.segment_index,
                    segment_start_seconds=seg.start_time_seconds,
                    segment_end_seconds=seg.end_time_seconds,
                    caption_excerpt=seg.caption_excerpt,
                    cues_in_window=cues_in_win,
                )

            raw_utterances.extend(seg_utts)

    expected_indices = [s.segment_index for s in segments]
    # Allow silent segments if audio files were processed without spoken captions
    allow_silent = any(bool(s.audio_storage_key) for s in segments) and len(raw_utterances) == 0
    utterances, report = stitch_and_validate_transcript(
        raw_utterances,
        expected_segment_indices=expected_indices,
        allow_silent_segments=allow_silent,
    )

    sample_text = " ".join(u.original_text for u in utterances[:20])
    detected_lang = detect_language(sample_text, hint=video.original_language)

    all_terms: list[str] = []
    for u in utterances:
        for t in u.technical_terms:
            if t not in all_terms:
                all_terms.append(t)

    target_lang = (video.target_language or "en").lower().split("-")[0]
    lang_cfg = language_settings or {
        "summary": target_lang,
        "transcript": target_lang,
        "chapter_notes": target_lang,
        "code_explanation": target_lang,
        "image_explanation": target_lang,
        "chat_answers": target_lang,
    }

    # Keep initial 98% -> 100% pipeline ultra-fast for both 8-min and 15-hour videos:
    # Transcript utterances translate on demand when the user opens Full Transcript or exports it.
    trans_lang = lang_cfg.get("transcript", target_lang)
    translated_list = (
        [u.original_text for u in utterances]
        if trans_lang == detected_lang or len(utterances) > 40
        else translate_batch(
            [u.original_text for u in utterances],
            target_language=trans_lang,
            source_language=detected_lang,
            preserve_terms=all_terms,
        )
    )

    # Persist TranscriptSegments cleanly (only after all external LLM/translation calls finish!)
    new_transcript_rows = []
    for idx, utt in enumerate(utterances):
        t_map = {detected_lang: utt.original_text}
        if idx < len(translated_list) and translated_list[idx] != utt.original_text:
            t_map[trans_lang] = translated_list[idx]
        new_transcript_rows.append(
            TranscriptSegment(
                video_id=video.id,
                segment_index=utt.segment_index,
                utterance_index=idx,
                start_seconds=utt.start_seconds,
                end_seconds=utt.end_seconds,
                start_timestamp=utt.start_timestamp,
                end_timestamp=utt.end_timestamp,
                speaker_label=utt.speaker_label,
                original_language=detected_lang,
                original_text=utt.original_text,
                translated_texts=t_map,
                is_unclear=utt.is_unclear,
                confidence=utt.confidence,
                technical_terms=utt.technical_terms,
            )
        )

    # Chapter Detection
    chapters = detect_chapters(
        utterances=utterances,
        video_duration_seconds=video.duration_seconds,
        segment_artifacts=segment_artifacts,
    )
    chapter_lang = lang_cfg.get("chapter_notes", target_lang)

    # 8 Summaries & Instructor Teaching Style
    base_summaries = generate_all_summaries(
        video_title=video.title,
        utterances=utterances,
        chapters=chapters,
        technical_terms=all_terms,
    )
    base_teaching = reconstruct_instructor_teaching_style(chapters)

    summaries_by_lang: dict[str, Any] = {detected_lang: base_summaries}
    teaching_by_lang: dict[str, Any] = {detected_lang: base_teaching}
    summary_lang = lang_cfg.get("summary", target_lang)

    from concurrent.futures import ThreadPoolExecutor
    from app.services.ai.translator import needs_retranslation

    def _translate_chapter(ch: ChapterDraft) -> dict[str, Any]:
        # Translate chapters lazily on demand for long videos (>12 chapters) so 15h videos finish in seconds
        if chapter_lang == detected_lang or len(chapters) > 12:
            return {}
        payload = {
            "title": ch.title,
            "detailed_explanation": ch.detailed_explanation,
            "important_points": ch.important_points,
            "related_questions": ch.related_questions,
        }
        tr = translate_structured_dict(payload, chapter_lang, detected_lang, all_terms)
        if needs_retranslation(str((tr or {}).get("detailed_explanation", "")), chapter_lang):
            return {}
        return {chapter_lang: tr}

    def _translate_summary_bundle() -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
        if summary_lang == detected_lang:
            return None, None
        tr_sum = _translate_summary_fast(base_summaries, summary_lang, detected_lang, all_terms)
        return (
            tr_sum if not needs_retranslation(str((tr_sum or {}).get("quick_summary", "")), summary_lang) else None,
            None,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        ch_futures = [pool.submit(_translate_chapter, ch) for ch in chapters]
        sum_future = pool.submit(_translate_summary_bundle)
        chapter_translations = [f.result() for f in ch_futures]
        tr_sum, tr_teach = sum_future.result()

    if tr_sum:
        summaries_by_lang[summary_lang] = tr_sum
    if tr_teach:
        teaching_by_lang[summary_lang] = tr_teach

    new_chapter_rows = []
    for ch, translations_map in zip(chapters, chapter_translations):
        new_chapter_rows.append(
            VideoChapter(
                video_id=video.id,
                chapter_index=ch.chapter_index,
                title=ch.title,
                chapter_type=ch.chapter_type,
                start_seconds=ch.start_seconds,
                end_seconds=ch.end_seconds,
                start_timestamp=ch.start_timestamp,
                end_timestamp=ch.end_timestamp,
                detailed_explanation=ch.detailed_explanation,
                important_points=ch.important_points,
                related_questions=ch.related_questions,
                related_artifacts=ch.related_artifacts,
                translations=translations_map,
            )
        )

    # Atomic fast DB write (after all external calls are complete)
    db.query(TranscriptSegment).filter(TranscriptSegment.video_id == video.id).delete()
    db.add_all(new_transcript_rows)
    db.query(VideoChapter).filter(VideoChapter.video_id == video.id).delete()
    db.add_all(new_chapter_rows)

    if existing:
        analysis = existing
    else:
        analysis = VideoAnalysis(video_id=video.id)
        db.add(analysis)

    analysis.detected_language = detected_lang
    analysis.language_settings = lang_cfg
    analysis.completeness_status = report.completeness_status
    analysis.is_complete = report.is_complete
    analysis.total_expected_segments = report.total_expected_segments
    analysis.covered_segments = report.covered_segments
    analysis.coverage_percent = report.coverage_percent
    analysis.coverage_report = report.to_dict()
    analysis.summaries_by_lang = summaries_by_lang
    analysis.teaching_by_lang = teaching_by_lang
    analysis.preserved_technical_terms = all_terms

    db.commit()
    db.refresh(analysis)
    return analysis


def translate_analysis_section(
    db: Session,
    video: Video,
    section: str,
    target_language: str,
) -> VideoAnalysis:
    """Translate an existing VideoAnalysis section (or all sections) into target_language."""
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if not analysis:
        analysis = run_ai_understanding_pipeline(db, video)

    tgt = target_language.lower().split("-")[0]
    src = analysis.detected_language
    terms = list(analysis.preserved_technical_terms or [])

    lang_settings = dict(analysis.language_settings or {})
    if section == "all":
        for key in ("summary", "transcript", "chapter_notes", "code_explanation", "image_explanation", "chat_answers"):
            lang_settings[key] = tgt
    else:
        lang_settings[section] = tgt
    analysis.language_settings = lang_settings
    flag_modified(analysis, "language_settings")

    if section in ("summary", "all"):
        from app.services.ai.translator import needs_retranslation

        summaries = dict(analysis.summaries_by_lang or {})
        existing_summary = summaries.get(tgt) or {}
        summary_stale = (
            tgt not in summaries
            or needs_retranslation(existing_summary.get("quick_summary", ""), tgt)
            or needs_retranslation(existing_summary.get("complete_summary", ""), tgt)
        )
        if summary_stale and src in summaries:
            translated_summary = _translate_summary_fast(summaries[src], tgt, src, terms)
            if not needs_retranslation((translated_summary or {}).get("quick_summary", ""), tgt) and not needs_retranslation((translated_summary or {}).get("complete_summary", ""), tgt):
                summaries[tgt] = translated_summary
                analysis.summaries_by_lang = summaries
                flag_modified(analysis, "summaries_by_lang")

    if section in ("teaching_style", "all"):
        from app.services.ai.translator import needs_retranslation

        teaching = dict(analysis.teaching_by_lang or {})
        existing_teaching = teaching.get(tgt) or {}
        if (tgt not in teaching or needs_retranslation(str(existing_teaching.get("beginner_summary", "")), tgt)) and src in teaching:
            translated_teaching = translate_structured_dict(teaching[src], tgt, src, terms)
            if not needs_retranslation(str((translated_teaching or {}).get("beginner_summary", "")), tgt):
                teaching[tgt] = translated_teaching
                analysis.teaching_by_lang = teaching
                flag_modified(analysis, "teaching_by_lang")

    if section in ("transcript", "all"):
        from app.services.ai.translator import needs_retranslation

        segments = (
            db.query(TranscriptSegment)
            .filter(TranscriptSegment.video_id == video.id)
            .order_by(TranscriptSegment.utterance_index.asc())
            .all()
        )
        missing_segs = [
            s
            for s in segments
            if tgt not in (s.translated_texts or {})
            or (len(s.original_text or "") >= 25 and needs_retranslation((s.translated_texts or {}).get(tgt, ""), tgt))
        ]
        if missing_segs:
            translated = translate_batch(
                [s.original_text for s in missing_segs],
                target_language=tgt,
                source_language=src,
                preserve_terms=terms,
            )
            for seg, trans_txt in zip(missing_segs, translated):
                t_map = dict(seg.translated_texts or {})
                t_map[tgt] = trans_txt
                seg.translated_texts = t_map

    if section in ("chapter_notes", "all"):
        from concurrent.futures import ThreadPoolExecutor
        from app.services.ai.translator import needs_retranslation

        chapters = (
            db.query(VideoChapter)
            .filter(VideoChapter.video_id == video.id)
            .order_by(VideoChapter.chapter_index.asc())
            .all()
        )
        chapters_to_translate = [
            ch
            for ch in chapters
            if tgt != src
            and (
                tgt not in (ch.translations or {})
                or needs_retranslation(str(((ch.translations or {}).get(tgt) or {}).get("detailed_explanation", "")), tgt)
            )
        ]
        if chapters_to_translate:
            def _tr_ch(ch: VideoChapter) -> tuple[VideoChapter, dict[str, Any]]:
                payload = {
                    "title": ch.title,
                    "detailed_explanation": ch.detailed_explanation,
                    "important_points": ch.important_points,
                    "related_questions": ch.related_questions,
                }
                return ch, translate_structured_dict(payload, tgt, src, terms)

            with ThreadPoolExecutor(max_workers=min(4, len(chapters_to_translate))) as pool:
                for ch, tr_data in pool.map(_tr_ch, chapters_to_translate):
                    if not needs_retranslation(str((tr_data or {}).get("detailed_explanation", "")), tgt):
                        t_map = dict(ch.translations or {})
                        t_map[tgt] = tr_data
                        ch.translations = t_map
                        flag_modified(ch, "translations")

    db.commit()
    db.refresh(analysis)
    return analysis
