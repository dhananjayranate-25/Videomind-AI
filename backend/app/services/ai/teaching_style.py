from typing import Any

from app.services.ai.chapter_detector import ChapterDraft
from app.services.ai.speech_to_text import UtteranceItem

TEACHING_STYLE_MODES = {
    "instructor_sequence": "Explain exactly in Instructor Teaching Sequence",
    "simple_language": "Explain in Simple Language",
    "detailed_educational": "Explain in Detailed Educational Style",
    "classroom_teacher": "Explain Like a Classroom Teacher",
    "practical_examples": "Explain With Practical Examples",
    "step_by_step": "Explain Step by Step",
}


def _find_matching_sentence(utterances: list[UtteranceItem], keywords: tuple[str, ...]) -> str | None:
    for u in utterances:
        lower = u.original_text.lower()
        if any(k in lower for k in keywords):
            return f"[{u.start_timestamp}] {u.original_text}"
    return None


def reconstruct_instructor_teaching_style(chapters: list[ChapterDraft]) -> dict[str, Any]:
    """
    Reconstruct the instructor's chronological teaching sequence across every topic/chapter.
    Strictly distinguishes:
    - Instructor's Original Explanation (never invented or fabricated)
    - AI's Additional Explanation
    - AI's Simplified Example
    """
    topics: list[dict[str, Any]] = []

    for idx, ch in enumerate(chapters):
        utts = ch.utterances
        next_ch = chapters[idx + 1] if idx + 1 < len(chapters) else None

        intro = f"[{ch.start_timestamp}] {utts[0].original_text}" if utts else ch.title
        why_stmt = _find_matching_sentence(
            utts, ("because", "why", "reason", "important", "need", "helps", "solve", "कारणे", "इसलिए")
        )
        definition_stmt = _find_matching_sentence(
            utts, (" is ", " means ", "defined as", "refers to", "म्हणजे", "क्या है")
        )
        example_stmt = _find_matching_sentence(
            utts, ("example", "for instance", "such as", "suppose", "imagine", "उदाहरण")
        )
        demo_stmt = _find_matching_sentence(
            utts, ("demo", "code", "let's write", "run", "terminal", "screen", "implement")
        )
        question_stmt = _find_matching_sentence(utts, ("?", "what if", "how does", "why do"))

        answer_stmt = None
        if question_stmt:
            q_idx = next(
                (i for i, u in enumerate(utts) if f"[{u.start_timestamp}] {u.original_text}" == question_stmt),
                -1,
            )
            if q_idx != -1 and q_idx + 1 < len(utts):
                answer_stmt = f"[{utts[q_idx + 1].start_timestamp}] {utts[q_idx + 1].original_text}"

        # Original instructor explanation strictly from transcript
        instructor_original = " ".join(u.original_text for u in utts) if utts else (
            "No spoken utterance captured for this segment."
        )

        # Clearly separated AI pedagogical additions
        ai_additional = (
            f"AI Study Context: In '{ch.title}' ({ch.start_timestamp}–{ch.end_timestamp}), "
            f"focus on the core takeaway: {ch.important_points[0] if ch.important_points else ch.title}."
        )
        ai_simplified = (
            f"AI Simplified Analogy: Think of '{ch.title}' as a building block that connects "
            f"the previous concept to '{next_ch.title}'."
            if next_ch
            else f"AI Simplified Analogy: '{ch.title}' consolidates the concepts covered in this session."
        )

        connection_next = (
            f"Leads into Chapter {next_ch.chapter_index + 1}: '{next_ch.title}' at {next_ch.start_timestamp}."
            if next_ch
            else "Final topic in the chronological sequence."
        )

        topics.append(
            {
                "topic_index": ch.chapter_index,
                "topic_title": ch.title,
                "start_timestamp": ch.start_timestamp,
                "end_timestamp": ch.end_timestamp,
                # 9 mandatory instructor elements (strictly grounded in transcript)
                "what_teacher_introduced": intro,
                "why_teacher_introduced": why_stmt
                or "Not explicitly stated as a separate rationale in the instructor's words.",
                "teachers_definition": definition_stmt
                or "No explicit formal definition spoken by the instructor in this segment.",
                "teachers_explanation": instructor_original,
                "teachers_examples": example_stmt
                or "No explicit example spoken by the instructor in this segment.",
                "teachers_practical_demo": demo_stmt
                or "No live code/practical demonstration spoken in this segment.",
                "teachers_questions": question_stmt
                or "No direct question posed by the instructor in this segment.",
                "teachers_answers": answer_stmt
                or "No follow-up answer spoken after a question in this segment.",
                "connection_to_next_topic": connection_next,
                # Explicit attribution boundary
                "instructor_original_explanation": instructor_original,
                "ai_additional_explanation": ai_additional,
                "ai_simplified_example": ai_simplified,
            }
        )

    # Style-specific formatted views
    style_views = {
        "instructor_sequence": {
            "label": TEACHING_STYLE_MODES["instructor_sequence"],
            "narrative": "\n\n".join(
                f"{t['topic_index'] + 1}. [{t['start_timestamp']}] {t['topic_title']}\n"
                f"Instructor: {t['instructor_original_explanation']}\n"
                f"Next: {t['connection_to_next_topic']}"
                for t in topics
            ),
        },
        "simple_language": {
            "label": TEACHING_STYLE_MODES["simple_language"],
            "narrative": "\n\n".join(
                f"{t['topic_index'] + 1}. {t['topic_title']} ({t['start_timestamp']})\n"
                f"In simple terms: {t['ai_simplified_example']}\n"
                f"Based on instructor's point: {t['what_teacher_introduced']}"
                for t in topics
            ),
        },
        "detailed_educational": {
            "label": TEACHING_STYLE_MODES["detailed_educational"],
            "narrative": "\n\n".join(
                f"## {t['topic_title']} ({t['start_timestamp']} - {t['end_timestamp']})\n"
                f"- Concept: {t['what_teacher_introduced']}\n"
                f"- Instructor Explanation: {t['instructor_original_explanation']}\n"
                f"- AI Additional Context: {t['ai_additional_explanation']}"
                for t in topics
            ),
        },
        "classroom_teacher": {
            "label": TEACHING_STYLE_MODES["classroom_teacher"],
            "narrative": "\n\n".join(
                f"Lesson Part {t['topic_index'] + 1}: {t['topic_title']} ({t['start_timestamp']})\n"
                f"Teacher's Words: {t['instructor_original_explanation']}\n"
                f"Class Check-in: {t['teachers_questions']} -> {t['teachers_answers']}"
                for t in topics
            ),
        },
        "practical_examples": {
            "label": TEACHING_STYLE_MODES["practical_examples"],
            "narrative": "\n\n".join(
                f"{t['topic_title']} ({t['start_timestamp']})\n"
                f"Instructor Example/Demo: {t['teachers_examples']} | {t['teachers_practical_demo']}\n"
                f"AI Simplified Example: {t['ai_simplified_example']}"
                for t in topics
            ),
        },
        "step_by_step": {
            "label": TEACHING_STYLE_MODES["step_by_step"],
            "narrative": "\n\n".join(
                f"Step {t['topic_index'] + 1} [{t['start_timestamp']}]: {t['topic_title']}\n"
                f"1) Introduce: {t['what_teacher_introduced']}\n"
                f"2) Explain: {t['teachers_explanation']}\n"
                f"3) Transition: {t['connection_to_next_topic']}"
                for t in topics
            ),
        },
    }

    return {
        "available_styles": TEACHING_STYLE_MODES,
        "topics": topics,
        "style_views": style_views,
    }
