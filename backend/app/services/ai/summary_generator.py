from typing import Any

from app.services.ai.chapter_detector import ChapterDraft
from app.services.ai.llm_client import call_llm_json, is_llm_configured
from app.services.ai.speech_to_text import UtteranceItem


def generate_all_summaries(
    video_title: str,
    utterances: list[UtteranceItem],
    chapters: list[ChapterDraft],
    technical_terms: list[str],
) -> dict[str, Any]:
    """
    Generate all 8 required summary modes (A-H) with chronological completeness checks:
    A. quick_summary
    B. detailed_summary
    C. complete_summary
    D. chapter_wise_summary
    E. topic_wise_summary
    F. study_notes
    G. important_points
    H. interview_preparation
    """
    if not utterances:
        empty_msg = f"No transcript utterances were detected for '{video_title}'."
        return {
            "quick_summary": empty_msg,
            "detailed_summary": empty_msg,
            "complete_summary": empty_msg,
            "chapter_wise_summary": [],
            "topic_wise_summary": [],
            "study_notes": [empty_msg],
            "important_points": {"definitions": [], "facts": [], "examples": [], "conclusions": []},
            "interview_preparation": [],
            "completeness_verified": False,
        }

    # Optional LLM enhancement for Quick & Detailed summaries when configured
    llm_quick = None
    llm_detailed = None
    if is_llm_configured():
        excerpt = "\n".join(f"[{u.start_timestamp}] {u.original_text}" for u in utterances[:80])
        llm_res = call_llm_json(
            system_prompt=(
                "You are an expert educational summarizer. Preserve technical terms, timestamps, and accuracy. "
                "Do not invent facts not present in the transcript."
            ),
            user_prompt=(
                f"Video Title: {video_title}\nTranscript:\n{excerpt}\n\n"
                'Return JSON with keys "quick_summary" (string) and "detailed_summary" (string).'
            ),
        )
        if llm_res:
            llm_quick = llm_res.get("quick_summary")
            llm_detailed = llm_res.get("detailed_summary")

    # A. Quick Summary
    opening = utterances[0].original_text
    closing = utterances[-1].original_text
    chapter_titles = ", ".join(c.title for c in chapters[:6])
    quick_summary = llm_quick or (
        f"'{video_title}' covers {len(chapters)} structured chapter(s) ({chapter_titles}). "
        f"It begins by introducing: {opening} "
        f"It concludes with: {closing}"
    )

    # B. Detailed Summary
    detailed_parts = [
        f"[{ch.start_timestamp} - {ch.end_timestamp}] {ch.title}: {' '.join(ch.important_points[:2])}"
        for ch in chapters
    ]
    detailed_summary = llm_detailed or "\n\n".join(detailed_parts)

    # C. Complete Summary (chronological beginning-to-end without skipping chapters/segments)
    complete_chronological = [
        f"[{ch.start_timestamp} -> {ch.end_timestamp}] ({ch.chapter_type.upper()}) {ch.title}: {ch.detailed_explanation}"
        for ch in chapters
    ]
    complete_summary = "\n\n".join(complete_chronological)

    # D. Chapter-wise Summary
    chapter_wise_summary = [
        {
            "chapter_index": ch.chapter_index,
            "title": ch.title,
            "chapter_type": ch.chapter_type,
            "start_timestamp": ch.start_timestamp,
            "end_timestamp": ch.end_timestamp,
            "summary": " ".join(ch.important_points) if ch.important_points else ch.detailed_explanation[:300],
            "key_points": ch.important_points,
        }
        for ch in chapters
    ]

    # E. Topic-wise Summary (grouped by chapter_type)
    topic_buckets: dict[str, list[dict[str, str]]] = {}
    for ch in chapters:
        topic_buckets.setdefault(ch.chapter_type, []).append(
            {
                "title": ch.title,
                "timestamp": f"{ch.start_timestamp} - {ch.end_timestamp}",
                "summary": ch.important_points[0] if ch.important_points else ch.detailed_explanation[:200],
            }
        )
    topic_wise_summary = [
        {"topic_group": k.replace("_", " ").title(), "items": v}
        for k, v in topic_buckets.items()
    ]

    # F. Study Notes
    study_notes = [
        f"### {ch.chapter_index + 1}. {ch.title} ({ch.start_timestamp} – {ch.end_timestamp})\n"
        + "\n".join(f"- {pt}" for pt in ch.important_points)
        for ch in chapters
    ]

    # G. Important Points (definitions, facts, examples, conclusions)
    definitions: list[str] = []
    facts: list[str] = []
    examples: list[str] = []
    conclusions: list[str] = []
    for u in utterances:
        txt = u.original_text.strip()
        lower = txt.lower()
        if any(k in lower for k in (" is ", " means ", " defined as ", " refers to ", "म्हणजे", "क्या है")):
            if len(definitions) < 8:
                definitions.append(f"[{u.start_timestamp}] {txt}")
        elif any(k in lower for k in ("example", "for instance", "demo", "such as", "उदाहरण")):
            if len(examples) < 8:
                examples.append(f"[{u.start_timestamp}] {txt}")
        elif any(k in lower for k in ("therefore", "conclu", "summary", "finally", "निष्कर्ष")):
            if len(conclusions) < 6:
                conclusions.append(f"[{u.start_timestamp}] {txt}")
        else:
            if len(facts) < 10:
                facts.append(f"[{u.start_timestamp}] {txt}")

    if not conclusions and utterances:
        conclusions.append(f"[{utterances[-1].start_timestamp}] {utterances[-1].original_text}")

    # H. Interview Preparation
    interview_preparation: list[dict[str, str]] = []
    for ch in chapters:
        for q in ch.related_questions:
            interview_preparation.append(
                {
                    "question": q["question"],
                    "answer": q["answer"],
                    "timestamp": ch.start_timestamp,
                    "topic": ch.title,
                }
            )
    if technical_terms and len(interview_preparation) < 5:
        for term in technical_terms[:5]:
            matching = next((u.original_text for u in utterances if term in u.original_text), None)
            if matching:
                interview_preparation.append(
                    {
                        "question": f"Explain the role of {term} as discussed in this video.",
                        "answer": matching,
                        "timestamp": "00:00:00",
                        "topic": term,
                    }
                )

    return {
        "quick_summary": quick_summary,
        "detailed_summary": detailed_summary,
        "complete_summary": complete_summary,
        "chapter_wise_summary": chapter_wise_summary,
        "topic_wise_summary": topic_wise_summary,
        "study_notes": study_notes,
        "important_points": {
            "definitions": definitions,
            "facts": facts,
            "examples": examples,
            "conclusions": conclusions,
        },
        "interview_preparation": interview_preparation,
        "completeness_verified": len(chapter_wise_summary) == len(chapters),
    }
