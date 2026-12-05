import re
from dataclasses import dataclass, field
from typing import Any

from app.services.ai.speech_to_text import UtteranceItem
from app.services.video.timestamps import format_timestamp

TRANSITION_CUES = (
    "next",
    "now let's",
    "now we will",
    "moving on",
    "let's look at",
    "another important",
    "in this section",
    "part ",
    "chapter ",
    "finally",
    "in conclusion",
    "to summarize",
    "पुढील",
    "आता आपण",
    "अब हम",
)
DEMO_CUES = ("demo", "example", "for instance", "let's write", "code", "terminal", "run this", "उदाहरण")
QUESTION_CUES = ("?", "why do we", "how does", "what is", "प्रश्न", "कसे", "क्या है")


@dataclass
class ChapterDraft:
    chapter_index: int
    title: str
    chapter_type: str
    start_seconds: float
    end_seconds: float
    start_timestamp: str
    end_timestamp: str
    detailed_explanation: str
    important_points: list[str] = field(default_factory=list)
    related_questions: list[dict[str, str]] = field(default_factory=list)
    related_artifacts: dict[str, Any] = field(default_factory=dict)
    utterances: list[UtteranceItem] = field(default_factory=list)


def _classify_chapter_type(index: int, total_groups: int, combined_text: str) -> str:
    lower = combined_text.lower()
    if index == 0:
        return "introduction"
    if index == total_groups - 1 and any(k in lower for k in ("conclu", "summar", "wrap up", "निष्कर्ष")):
        return "conclusion"
    if any(k in lower for k in DEMO_CUES):
        return "demonstration"
    if any(k in lower for k in QUESTION_CUES):
        return "discussion"
    return "concept"


def _derive_chapter_title(index: int, utterances: list[UtteranceItem], chapter_type: str) -> str:
    if not utterances:
        return f"Chapter {index + 1}"
    first_sentence = utterances[0].original_text.strip()
    # Extract a crisp heading from the opening utterance
    clean = re.sub(r"^(?:so|now|okay|alright|next|welcome to)\s+", "", first_sentence, flags=re.IGNORECASE)
    words = clean.split()
    snippet = " ".join(words[:9]).rstrip(".,;:!?")
    if not snippet:
        return f"Chapter {index + 1}: {chapter_type.title()}"
    if len(words) > 9:
        snippet += "..."
    return snippet


def detect_chapters(
    utterances: list[UtteranceItem],
    video_duration_seconds: float,
    segment_artifacts: dict[int, dict[str, Any]] | None = None,
    target_chapter_duration_seconds: float = 300.0,
) -> list[ChapterDraft]:
    """
    Detect topic transitions, chapter beginnings, demonstrations, and conclusions
    across short or 10+ hour videos while preserving full chronological coverage.
    """
    if not utterances:
        end_sec = max(0.0, float(video_duration_seconds))
        return [
            ChapterDraft(
                chapter_index=0,
                title="Complete Video Overview",
                chapter_type="introduction",
                start_seconds=0.0,
                end_seconds=end_sec,
                start_timestamp="00:00:00",
                end_timestamp=format_timestamp(end_sec),
                detailed_explanation="No spoken utterances were available in the source transcript.",
                important_points=[],
                related_questions=[],
                related_artifacts={},
                utterances=[],
            )
        ]

    groups: list[list[UtteranceItem]] = []
    current_group: list[UtteranceItem] = []
    group_start = utterances[0].start_seconds

    for idx, utt in enumerate(utterances):
        lower = utt.original_text.lower()
        elapsed = utt.start_seconds - group_start
        is_transition = any(cue in lower for cue in TRANSITION_CUES)
        should_split = False

        if current_group:
            if elapsed >= target_chapter_duration_seconds:
                should_split = True
            elif elapsed >= 90.0 and is_transition:
                should_split = True
            elif utt.segment_index != current_group[-1].segment_index and elapsed >= 180.0:
                should_split = True

        if should_split:
            groups.append(current_group)
            current_group = [utt]
            group_start = utt.start_seconds
        else:
            current_group.append(utt)

    if current_group:
        groups.append(current_group)

    chapters: list[ChapterDraft] = []
    total_groups = len(groups)
    for c_idx, grp in enumerate(groups):
        combined_text = " ".join(u.original_text for u in grp)
        c_type = _classify_chapter_type(c_idx, total_groups, combined_text)
        title = _derive_chapter_title(c_idx, grp, c_type)
        start_s = grp[0].start_seconds
        end_s = grp[-1].end_seconds
        if c_idx == total_groups - 1 and video_duration_seconds > end_s:
            end_s = video_duration_seconds

        # Extract important points (first 4 distinct informative sentences)
        important_points: list[str] = []
        for u in grp:
            txt = u.original_text.strip()
            if len(txt) >= 20 and txt not in important_points:
                important_points.append(txt)
            if len(important_points) >= 4:
                break

        # Extract or formulate related Q&A
        related_questions: list[dict[str, str]] = []
        for u in grp:
            if "?" in u.original_text:
                related_questions.append(
                    {
                        "question": u.original_text.strip(),
                        "answer": grp[min(len(grp) - 1, grp.index(u) + 1)].original_text.strip()
                        if grp.index(u) + 1 < len(grp)
                        else combined_text[:240],
                    }
                )
        if not related_questions and important_points:
            related_questions.append(
                {
                    "question": f"What is the core concept explained in '{title}'?",
                    "answer": important_points[0],
                }
            )

        # Link any audio chunks / frames from covered segments
        seg_indices = sorted({u.segment_index for u in grp})
        artifacts: dict[str, Any] = {"segment_indices": seg_indices, "frame_keys": [], "audio_keys": []}
        if segment_artifacts:
            for s_idx in seg_indices:
                art = segment_artifacts.get(s_idx) or {}
                if art.get("audio_storage_key"):
                    artifacts["audio_keys"].append(art["audio_storage_key"])
                for fk in art.get("frame_storage_keys") or []:
                    artifacts["frame_keys"].append(fk)

        chapters.append(
            ChapterDraft(
                chapter_index=c_idx,
                title=title,
                chapter_type=c_type,
                start_seconds=round(start_s, 3),
                end_seconds=round(end_s, 3),
                start_timestamp=format_timestamp(start_s),
                end_timestamp=format_timestamp(end_s),
                detailed_explanation=combined_text,
                important_points=important_points,
                related_questions=related_questions[:3],
                related_artifacts=artifacts,
                utterances=grp,
            )
        )

    return chapters
