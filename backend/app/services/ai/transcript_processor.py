from dataclasses import dataclass
from typing import Any

from app.services.ai.speech_to_text import UtteranceItem


@dataclass
class TranscriptValidationReport:
    is_complete: bool
    completeness_status: str  # complete | incomplete_missing_segments
    total_expected_segments: int
    covered_segments: int
    coverage_percent: float
    missing_segment_indices: list[int]
    duplicate_utterances_removed: int
    timestamp_anomalies_fixed: int
    unclear_utterance_count: int
    cross_chunk_bridges: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_complete": self.is_complete,
            "completeness_status": self.completeness_status,
            "total_expected_segments": self.total_expected_segments,
            "covered_segments": self.covered_segments,
            "coverage_percent": self.coverage_percent,
            "missing_segment_indices": self.missing_segment_indices,
            "duplicate_utterances_removed": self.duplicate_utterances_removed,
            "timestamp_anomalies_fixed": self.timestamp_anomalies_fixed,
            "unclear_utterance_count": self.unclear_utterance_count,
            "cross_chunk_bridges": self.cross_chunk_bridges,
        }


def _normalize_for_dedup(text: str) -> str:
    return " ".join((text or "").lower().split())


def stitch_and_validate_transcript(
    utterances: list[UtteranceItem],
    expected_segment_indices: list[int],
    allow_silent_segments: bool = False,
) -> tuple[list[UtteranceItem], TranscriptValidationReport]:
    """
    Combine chunked utterances into a strict chronological transcript:
    - Sort chronologically by (start_seconds, segment_index)
    - Fix inverted or overlapping timestamp anomalies
    - Remove duplicate utterances across chunk boundaries
    - Validate segment coverage and report missing segments
    """
    sorted_items = sorted(utterances, key=lambda u: (u.start_seconds, u.segment_index))

    deduped: list[UtteranceItem] = []
    duplicates_removed = 0
    anomalies_fixed = 0
    cross_chunk_bridges = 0

    for item in sorted_items:
        norm = _normalize_for_dedup(item.original_text)
        if not norm:
            continue

        if item.end_seconds < item.start_seconds:
            item.end_seconds = item.start_seconds
            anomalies_fixed += 1

        if deduped:
            prev = deduped[-1]
            prev_norm = _normalize_for_dedup(prev.original_text)
            # Duplicate detection across adjacent or overlapping chunk boundaries
            if norm == prev_norm and abs(item.start_seconds - prev.start_seconds) <= 15.0:
                duplicates_removed += 1
                continue
            if item.segment_index != prev.segment_index:
                cross_chunk_bridges += 1

        deduped.append(item)

    covered_set = {u.segment_index for u in deduped}
    expected_set = sorted(set(expected_segment_indices))
    missing = [idx for idx in expected_set if idx not in covered_set]

    total_expected = len(expected_set)
    covered_count = len(expected_set) - len(missing)
    coverage_pct = round((covered_count / total_expected) * 100.0, 2) if total_expected > 0 else 100.0

    is_complete = (len(missing) == 0) if not allow_silent_segments else True
    completeness_status = "complete" if is_complete else "incomplete_missing_segments"

    unclear_count = sum(1 for u in deduped if u.is_unclear)

    report = TranscriptValidationReport(
        is_complete=is_complete,
        completeness_status=completeness_status,
        total_expected_segments=total_expected,
        covered_segments=covered_count,
        coverage_percent=coverage_pct,
        missing_segment_indices=missing,
        duplicate_utterances_removed=duplicates_removed,
        timestamp_anomalies_fixed=anomalies_fixed,
        unclear_utterance_count=unclear_count,
        cross_chunk_bridges=cross_chunk_bridges,
    )
    return deduped, report
