import subprocess
from pathlib import Path

from app.core.exceptions import ValidationError
from app.services.media_tools import get_ffmpeg_executable, probe_media_file
from app.services.video.timestamps import format_timestamp


def extract_authorized_frames_for_window(
    source_media_path: Path,
    output_dir: Path,
    start_seconds: float,
    duration_seconds: float,
    frame_interval_seconds: int = 60,
    segment_index: int = 0,
) -> list[dict]:
    """
    Extract representative video frames within [start_seconds, start_seconds + duration_seconds)
    at a configured interval without decoding the rest of a multi-hour video.
    """
    probe = probe_media_file(source_media_path)
    if not probe.has_video:
        return []

    ffmpeg = get_ffmpeg_executable()
    output_dir.mkdir(parents=True, exist_ok=True)
    interval = max(1, int(frame_interval_seconds))
    safe_duration = max(0.5, float(duration_seconds))

    # Sample at specific timestamps across the window for exact timestamp alignment
    offsets: list[float] = []
    offset = 0.0
    while offset < safe_duration:
        offsets.append(offset)
        offset += interval
    if not offsets:
        offsets = [0.0]

    extracted: list[dict] = []
    for frame_idx, rel_offset in enumerate(offsets):
        abs_time = round(float(start_seconds) + rel_offset, 3)
        file_name = f"seg_{segment_index:05d}_frame_{frame_idx:03d}.jpg"
        out_path = output_dir / file_name
        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{abs_time:.3f}",
            "-i",
            str(source_media_path),
            "-frames:v",
            "1",
            "-vf",
            "scale=1280:-2",
            "-q:v",
            "3",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 0 and out_path.exists():
            extracted.append(
                {
                    "local_path": out_path,
                    "file_name": file_name,
                    "timestamp_seconds": abs_time,
                    "timestamp_formatted": format_timestamp(abs_time),
                }
            )
    return extracted
