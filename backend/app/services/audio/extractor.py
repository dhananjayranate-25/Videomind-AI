import subprocess
from pathlib import Path

from app.core.exceptions import ValidationError
from app.services.media_tools import get_ffmpeg_executable, probe_media_file


def extract_authorized_audio_segment(
    source_media_path: Path,
    output_audio_path: Path,
    start_seconds: float,
    duration_seconds: float,
    sample_rate: int = 16000,
    channels: int = 1,
) -> Path:
    """
    Extract an audio segment directly from an authorized media file using fast input seeking.
    Designed for 10+ hour videos: only decodes the requested [start_seconds, start_seconds + duration_seconds)
    window so RAM and CPU stay bounded.
    """
    probe = probe_media_file(source_media_path)
    if not probe.has_audio:
        raise ValidationError(
            "Source media does not contain an audio stream.",
            code="NO_AUDIO_STREAM",
        )

    ffmpeg = get_ffmpeg_executable()
    output_audio_path.parent.mkdir(parents=True, exist_ok=True)
    safe_duration = max(0.5, float(duration_seconds))

    cmd = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, float(start_seconds)):.3f}",
        "-t",
        f"{safe_duration:.3f}",
        "-i",
        str(source_media_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(sample_rate),
        "-ac",
        str(channels),
        str(output_audio_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not output_audio_path.exists():
        raise ValidationError(
            f"FFmpeg audio extraction failed: {proc.stderr.strip() or 'unknown error'}",
            code="AUDIO_EXTRACTION_FAILED",
        )
    return output_audio_path
