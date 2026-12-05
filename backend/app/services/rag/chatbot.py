import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.rag_chat import ChatMessage, VideoKnowledgeChunk
from app.models.video import Video
from app.services.ai.llm_client import call_llm_json, is_llm_configured
from app.services.ai.translator import translate_text
from app.services.rag.embeddings import compute_embedding, cosine_similarity
from app.services.rag.indexer import index_complete_video_knowledge

TIMESTAMP_RE = re.compile(r"\b(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\b")
WORD_RE = re.compile(r"[a-zA-Z0-9_\u0900-\u097F]+")
STOP_WORDS = {
    "what", "is", "the", "a", "an", "for", "in", "of", "to", "and", "or", "how",
    "why", "when", "where", "who", "which", "this", "that", "it", "on", "with",
    "at", "by", "from", "are", "was", "were", "be", "do", "does", "did", "can",
    "could", "about", "me", "my", "you", "your", "tell", "give", "explain", "show",
}


def _parse_timestamp_query(question: str) -> Optional[float]:
    m = TIMESTAMP_RE.search(question or "")
    if not m:
        return None
    if m.group(1) is not None:
        hrs, mins, secs = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        hrs, mins, secs = 0, int(m.group(1) or 0), int(m.group(2))
        if m.group(1) is None:
            hrs = 0
            mins = int(m.group(2))
            secs = int(m.group(3))
    return float(hrs * 3600 + mins * 60 + secs)


def _score_chunk(
    chunk: VideoKnowledgeChunk,
    q_vec: list[float],
    q_tokens: set[str],
    target_ts: Optional[float],
    q_lower: str,
) -> float:
    sem_score = cosine_similarity(q_vec, chunk.embedding or [])
    c_tokens = set(WORD_RE.findall(f"{chunk.title} {chunk.content}".lower()))
    overlap = len(q_tokens & c_tokens) / max(1, len(q_tokens))

    bonus = 0.0
    if target_ts is not None:
        if chunk.start_seconds <= target_ts <= max(chunk.end_seconds, chunk.start_seconds + 60.0):
            bonus += 0.85
        else:
            dist = min(abs(target_ts - chunk.start_seconds), abs(target_ts - chunk.end_seconds))
            if dist <= 300.0:
                bonus += 0.35

    if "last chapter" in q_lower and chunk.chunk_type == "chapter" and chunk.metadata_json.get("is_last_chapter"):
        bonus += 0.95
    if ("interview" in q_lower or "questions" in q_lower) and chunk.metadata_json.get("summary_type") == "interview_preparation":
        bonus += 0.75
    if ("code" in q_lower or "python" in q_lower or "java" in q_lower or "react" in q_lower) and chunk.chunk_type == "code":
        bonus += 0.45
    if ("diagram" in q_lower or "image" in q_lower or "slide" in q_lower or "architecture" in q_lower) and chunk.chunk_type == "visual":
        bonus += 0.45

    return sem_score * 0.55 + overlap * 0.45 + bonus


def _format_mode_response(
    mode: str,
    question: str,
    top_chunks: list[tuple[float, VideoKnowledgeChunk]],
    video_title: str,
) -> tuple[str, str, bool]:
    """
    Build grounded video_based_answer and separated additional_ai_knowledge
    according to the selected chat mode.
    """
    if not top_chunks or top_chunks[0][0] < 0.14:
        return (
            f"The analyzed content of '{video_title}' does not contain a clear answer to: '{question}'.",
            "Additional AI Knowledge: No matching evidence was found in the video transcript, chapters, code, or visuals.",
            True,
        )

    evidence_lines = [
        f"[{c.timestamp_label}] ({c.chunk_type}) {c.title}: {c.content[:420]}"
        for _score, c in top_chunks
    ]
    combined_evidence = "\n\n".join(evidence_lines)

    if mode == "mcqs":
        video_ans = "Video-Based MCQs:\n" + "\n".join(
            f"{i + 1}. Based on [{c.timestamp_label}] ({c.title}): What is explained here?\n"
            f"   Answer: {c.content[:180]}"
            for i, (_s, c) in enumerate(top_chunks[:3])
        )
    elif mode == "flashcards":
        video_ans = "Video-Based Flashcards:\n" + "\n".join(
            f"Front: {c.title} [{c.timestamp_label}]\nBack: {c.content[:200]}"
            for _s, c in top_chunks[:4]
        )
    elif mode == "interview_questions":
        video_ans = "Video-Based Interview Questions:\n" + "\n".join(
            f"Q{i + 1} [{c.timestamp_label}]: Explain {c.title}.\nA: {c.content[:220]}"
            for i, (_s, c) in enumerate(top_chunks[:4])
        )
    elif mode == "coding_questions":
        code_chunks = [c for _s, c in top_chunks if c.chunk_type == "code"]
        target = code_chunks or [c for _s, c in top_chunks[:2]]
        video_ans = "Video-Based Coding Practice:\n" + "\n\n".join(
            f"[{c.timestamp_label}] {c.title}:\n{c.content[:400]}" for c in target
        )
    elif mode == "revision_notes":
        video_ans = "Video-Based Revision Notes:\n" + "\n".join(
            f"- [{c.timestamp_label}] {c.title}: {c.content[:200]}" for _s, c in top_chunks
        )
    elif mode == "simple_language":
        video_ans = (
            f"In simple terms from '{video_title}':\n"
            + "\n".join(f"- At {c.timestamp_label}: {c.content[:240]}" for _s, c in top_chunks[:3])
        )
    else:
        video_ans = f"From '{video_title}':\n\n{combined_evidence}"

    additional_ai = (
        f"Additional AI Study Tip ({mode.replace('_', ' ')}): "
        "Review the cited timestamps above in chronological order for complete context."
    )
    return video_ans, additional_ai, False


def answer_video_question(
    db: Session,
    video: Video,
    question: str,
    history: list[ChatMessage],
    language: str = "en",
    mode: str = "ask_anything",
) -> dict[str, Any]:
    """
    Retrieve relevant chunks across the ENTIRE video knowledge base (00:00:00 to end),
    incorporate session follow-up context, and produce a grounded, cited, multilingual answer.
    """
    index_complete_video_knowledge(db, video)

    # Use native pgvector <=> cosine_distance pre-filtering when running on PostgreSQL
    recent_context = " ".join(m.content for m in history[-4:] if m.role == "user")
    enriched_query = f"{recent_context} {question}".strip() if len(question.split()) <= 5 and recent_context else question

    q_vec = compute_embedding(enriched_query)
    raw_tokens = set(WORD_RE.findall(enriched_query.lower()))
    q_tokens = {t for t in raw_tokens if t not in STOP_WORDS and len(t) >= 2} or raw_tokens
    target_ts = _parse_timestamp_query(question)
    q_lower = question.lower()

    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql" and target_ts is None:
        chunks = (
            db.query(VideoKnowledgeChunk)
            .filter(VideoKnowledgeChunk.video_id == video.id)
            .order_by(VideoKnowledgeChunk.embedding.cosine_distance(q_vec))
            .limit(40)
            .all()
        )
    else:
        chunks = (
            db.query(VideoKnowledgeChunk)
            .filter(VideoKnowledgeChunk.video_id == video.id)
            .all()
        )

    scored = [
        (_score_chunk(c, q_vec, q_tokens, target_ts, q_lower), c)
        for c in chunks
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    top_chunks = [(round(s, 4), c) for s, c in scored[:5] if s > 0.05]

    # Grounding check: if no timestamp/structural cue and zero meaningful content-word overlap,
    # require strong semantic similarity before claiming the answer is in the video.
    has_grounding = False
    if top_chunks:
        best_score, best_chunk = top_chunks[0]
        best_tokens = set(WORD_RE.findall(f"{best_chunk.title} {best_chunk.content}".lower()))
        best_overlap = len(q_tokens & best_tokens) / max(1, len(q_tokens))
        if target_ts is not None or "last chapter" in q_lower or best_overlap > 0.0 or best_score >= 0.45:
            has_grounding = True

    if not has_grounding:
        top_chunks = []

    not_found = False
    video_ans = ""
    additional_ai = ""

    if is_llm_configured() and top_chunks and top_chunks[0][0] >= 0.14:
        context_block = "\n\n".join(
            f"[{c.timestamp_label}] ({c.chunk_type}) {c.title}:\n{c.content[:800]}"
            for _s, c in top_chunks
        )
        hist_block = "\n".join(f"{m.role}: {m.content[:200]}" for m in history[-6:])
        llm_res = call_llm_json(
            system_prompt=(
                f"You are VideoMind AI. Answer ONLY using the provided video context in {language}. "
                "Keep code blocks in their original programming language. "
                "Return JSON: {\"video_based_answer\": \"...\", \"additional_ai_knowledge\": \"...\", \"not_found_in_video\": false}."
            ),
            user_prompt=(
                f"Mode: {mode}\nConversation History:\n{hist_block}\n\n"
                f"Video Context:\n{context_block}\n\nQuestion: {question}"
            ),
        )
        if llm_res and isinstance(llm_res.get("video_based_answer"), str):
            video_ans = llm_res["video_based_answer"]
            additional_ai = str(llm_res.get("additional_ai_knowledge") or "")
            not_found = bool(llm_res.get("not_found_in_video", False))

    if not video_ans:
        video_ans, additional_ai, not_found = _format_mode_response(
            mode, question, top_chunks, video.title
        )
        tgt = (language or "en").lower().split("-")[0]
        if tgt != "en":
            video_ans = translate_text(video_ans, target_language=tgt, source_language="en")
            additional_ai = translate_text(additional_ai, target_language=tgt, source_language="en")

    sources = [
        {
            "chunk_type": c.chunk_type,
            "timestamp_label": c.timestamp_label,
            "title": c.title,
            "snippet": c.content[:220],
            "score": score,
        }
        for score, c in top_chunks
    ]

    full_content = f"{video_ans}\n\n---\n{additional_ai}" if additional_ai else video_ans
    return {
        "content": full_content,
        "video_based_answer": video_ans,
        "additional_ai_knowledge": additional_ai,
        "sources": sources,
        "not_found_in_video": not_found,
    }
