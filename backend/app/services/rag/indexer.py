from sqlalchemy.orm import Session

from app.models.extracted_code_block import ExtractedCodeBlock
from app.models.extracted_visual import ExtractedVisual
from app.models.rag_chat import VideoKnowledgeChunk
from app.models.transcript_segment import TranscriptSegment
from app.models.video import Video
from app.models.video_analysis import VideoAnalysis
from app.models.video_chapter import VideoChapter
from app.services.rag.embeddings import compute_embedding


def index_complete_video_knowledge(
    db: Session,
    video: Video,
    force_reindex: bool = False,
) -> int:
    """
    Index the complete video knowledge base into VideoKnowledgeChunk rows:
    - Original & Translated Transcript (all segments from 00:00:00 to end)
    - Summaries & Interview Q&A
    - Chapter Notes
    - Extracted Programming Code & Explanations
    - Extracted Visuals & Image Explanations
    """
    existing_count = (
        db.query(VideoKnowledgeChunk)
        .filter(VideoKnowledgeChunk.video_id == video.id)
        .count()
    )
    if existing_count > 0 and not force_reindex:
        return existing_count

    db.query(VideoKnowledgeChunk).filter(VideoKnowledgeChunk.video_id == video.id).delete()
    chunks_to_add: list[VideoKnowledgeChunk] = []
    idx_counter = 0

    def _add_chunk(
        chunk_type: str,
        title: str,
        content: str,
        start_s: float = 0.0,
        end_s: float = 0.0,
        ts_label: str = "00:00:00",
        lang: str = "en",
        meta: dict | None = None,
    ) -> None:
        nonlocal idx_counter
        clean_content = (content or "").strip()
        if not clean_content:
            return
        chunks_to_add.append(
            VideoKnowledgeChunk(
                video_id=video.id,
                chunk_index=idx_counter,
                chunk_type=chunk_type,
                language=lang,
                start_seconds=start_s,
                end_seconds=end_s,
                timestamp_label=ts_label,
                title=title[:300],
                content=clean_content,
                metadata_json=meta or {},
                embedding=compute_embedding(f"{title}\n{clean_content}"),
            )
        )
        idx_counter += 1

    # 1. Transcript Utterances (grouped in windows of 4 utterances to keep context tight across 10h videos)
    utterances = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.video_id == video.id)
        .order_by(TranscriptSegment.utterance_index.asc())
        .all()
    )
    window_size = 4
    for i in range(0, len(utterances), window_size):
        grp = utterances[i : i + window_size]
        orig_text = "\n".join(f"[{u.start_timestamp}] {u.speaker_label}: {u.original_text}" for u in grp)
        _add_chunk(
            chunk_type="transcript",
            title=f"Transcript {grp[0].start_timestamp} - {grp[-1].end_timestamp}",
            content=orig_text,
            start_s=grp[0].start_seconds,
            end_s=grp[-1].end_seconds,
            ts_label=grp[0].start_timestamp,
            lang=grp[0].original_language,
            meta={"segment_indices": [u.segment_index for u in grp]},
        )
        # Also index any translated versions
        for lang_code in (grp[0].translated_texts or {}):
            if lang_code != grp[0].original_language:
                tr_text = "\n".join(
                    f"[{u.start_timestamp}] {(u.translated_texts or {}).get(lang_code, u.original_text)}"
                    for u in grp
                )
                _add_chunk(
                    chunk_type="translated_transcript",
                    title=f"Translated Transcript ({lang_code}) {grp[0].start_timestamp}",
                    content=tr_text,
                    start_s=grp[0].start_seconds,
                    end_s=grp[-1].end_seconds,
                    ts_label=grp[0].start_timestamp,
                    lang=lang_code,
                )

    # 2. Summaries
    analysis = db.query(VideoAnalysis).filter(VideoAnalysis.video_id == video.id).first()
    if analysis:
        for lang_code, sum_dict in (analysis.summaries_by_lang or {}).items():
            for key in ("quick_summary", "detailed_summary", "complete_summary"):
                if sum_dict.get(key):
                    _add_chunk(
                        chunk_type="summary",
                        title=f"{key.replace('_', ' ').title()} ({lang_code})",
                        content=str(sum_dict[key]),
                        lang=lang_code,
                        meta={"summary_type": key},
                    )
            if sum_dict.get("interview_preparation"):
                qa_text = "\n".join(
                    f"Q: {q.get('question')} | A: {q.get('answer')} [{q.get('timestamp')}]"
                    for q in sum_dict["interview_preparation"]
                )
                _add_chunk(
                    chunk_type="summary",
                    title=f"Interview Questions ({lang_code})",
                    content=qa_text,
                    lang=lang_code,
                    meta={"summary_type": "interview_preparation"},
                )

    # 3. Chapters
    chapters = (
        db.query(VideoChapter)
        .filter(VideoChapter.video_id == video.id)
        .order_by(VideoChapter.chapter_index.asc())
        .all()
    )
    for ch in chapters:
        pts = "\n".join(f"- {p}" for p in (ch.important_points or []))
        _add_chunk(
            chunk_type="chapter",
            title=f"Chapter {ch.chapter_index + 1}: {ch.title}",
            content=f"{ch.detailed_explanation}\n{pts}",
            start_s=ch.start_seconds,
            end_s=ch.end_seconds,
            ts_label=ch.start_timestamp,
            meta={"chapter_index": ch.chapter_index, "is_last_chapter": (ch == chapters[-1])},
        )

    # 4. Programming Code & Explanations
    code_blocks = (
        db.query(ExtractedCodeBlock)
        .filter(ExtractedCodeBlock.video_id == video.id)
        .order_by(ExtractedCodeBlock.block_index.asc())
        .all()
    )
    for cb in code_blocks:
        expl = cb.explanation_data or {}
        io_out = (expl.get("input_output") or {}).get("output", "")
        code_doc = (
            f"Language: {cb.programming_language}\nTopic: {cb.topic_name}\n"
            f"Code:\n{cb.original_code}\n"
            f"Explanation: {expl.get('detailed_explanation', '')}\n"
            f"Output: {io_out}"
        )
        _add_chunk(
            chunk_type="code",
            title=f"Code ({cb.programming_language}): {cb.topic_name}",
            content=code_doc,
            start_s=cb.start_seconds,
            end_s=cb.start_seconds + 30.0,
            ts_label=cb.video_timestamp,
            meta={"programming_language": cb.programming_language, "block_index": cb.block_index},
        )

    # 5. Visuals & Image Explanations
    visuals = (
        db.query(ExtractedVisual)
        .filter(ExtractedVisual.video_id == video.id)
        .order_by(ExtractedVisual.figure_number.asc())
        .all()
    )
    for vis in visuals:
        expl = vis.explanation_data or {}
        comps = " ".join(
            f"{c.get('component')}: {c.get('explanation')}"
            for c in (expl.get("component_wise_explanation") or [])
        )
        vis_doc = (
            f"Figure {vis.figure_number}: {vis.title} ({vis.visual_category})\n"
            f"Description: {expl.get('image_description', '')}\n"
            f"Details: {expl.get('detailed_explanation', '')}\n"
            f"Components: {comps}\n"
            f"OCR Text: {vis.ocr_text or ''}"
        )
        _add_chunk(
            chunk_type="visual",
            title=f"Figure {vis.figure_number}: {vis.title}",
            content=vis_doc,
            start_s=vis.timestamp_seconds,
            end_s=vis.timestamp_seconds + 10.0,
            ts_label=vis.timestamp_formatted,
            meta={"figure_number": vis.figure_number, "category": vis.visual_category},
        )

    for c in chunks_to_add:
        db.add(c)
    db.commit()
    return len(chunks_to_add)
