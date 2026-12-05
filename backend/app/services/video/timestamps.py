import math
from dataclasses import dataclass
from typing import Any


def format_timestamp(seconds: float, include_ms: bool = False) -> str:
    """Convert seconds into HH:MM:SS (or HH:MM:SS.mmm) supporting 10+ hour durations."""
    safe_seconds = max(0.0, float(seconds))
    total_ms = int(round(safe_seconds * 1000))
    ms = total_ms % 1000
    total_sec = total_ms // 1000
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    if include_ms:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}.{ms:03d}"
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


@dataclass(frozen=True)
class SegmentWindow:
    index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    start_timestamp: str
    end_timestamp: str


def build_segment_windows(total_duration_seconds: float, chunk_seconds: int = 300) -> list[SegmentWindow]:
    """Partition an arbitrary-length video (including 10+ hours) into deterministic time windows."""
    chunk = max(30, int(chunk_seconds))
    duration = max(0.0, float(total_duration_seconds))
    if duration <= 0.0:
        return [
            SegmentWindow(
                index=0,
                start_seconds=0.0,
                end_seconds=0.0,
                duration_seconds=0.0,
                start_timestamp="00:00:00",
                end_timestamp="00:00:00",
            )
        ]

    total_windows = max(1, math.ceil(duration / chunk))
    windows: list[SegmentWindow] = []
    for idx in range(total_windows):
        start = float(idx * chunk)
        end = min(duration, float((idx + 1) * chunk))
        seg_dur = round(max(0.0, end - start), 3)
        if seg_dur <= 0.0 and idx > 0:
            break
        windows.append(
            SegmentWindow(
                index=idx,
                start_seconds=round(start, 3),
                end_seconds=round(end, 3),
                duration_seconds=seg_dur,
                start_timestamp=format_timestamp(start),
                end_timestamp=format_timestamp(end),
            )
        )
    return windows


def align_captions_to_segment(
    caption_cues: list[dict[str, Any]],
    start_seconds: float,
    end_seconds: float,
) -> str:
    """Collect caption text whose timestamp overlaps [start_seconds, end_seconds)."""
    excerpts: list[str] = []
    for cue in caption_cues:
        cue_start = float(cue.get("start_seconds", 0.0))
        cue_end = float(cue.get("end_seconds", cue_start))
        if cue_end >= start_seconds and cue_start < end_seconds:
            text = str(cue.get("text", "")).strip()
            if text:
                excerpts.append(text)
    return " ".join(excerpts).strip()


def build_timestamp_manifest(
    video_id: str,
    title: str,
    duration_seconds: float,
    segments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate a structured timestamp manifest tying audio chunks, frames, and captions together."""
    return {
        "video_id": video_id,
        "title": title,
        "duration_seconds": round(duration_seconds, 3),
        "duration_formatted": format_timestamp(duration_seconds),
        "total_segments": len(segments),
        "segments": segments,
    }
