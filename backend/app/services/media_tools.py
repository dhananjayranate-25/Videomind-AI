import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.exceptions import ValidationError

DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
VIDEO_STREAM_RE = re.compile(r"Stream\s+#\d+:\d+.*:\s*Video:")
AUDIO_STREAM_RE = re.compile(r"Stream\s+#\d+:\d+.*:\s*Audio:")


@dataclass(frozen=True)
class MediaProbeResult:
    duration_seconds: float
    has_audio: bool
    has_video: bool
    format_name: str = "unknown"


def get_ffmpeg_executable() -> str:
    """Resolve system ffmpeg or fall back to imageio-ffmpeg bundled binary."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise ValidationError(
            "FFmpeg executable not found. Install FFmpeg or ensure imageio-ffmpeg is installed.",
            code="FFMPEG_NOT_FOUND",
        ) from exc


def get_ffprobe_executable() -> Optional[str]:
    """Resolve system ffprobe if available."""
    return shutil.which("ffprobe")


def probe_media_file(media_path: Path) -> MediaProbeResult:
    """Inspect an authorized local media file for duration, audio stream, and video stream."""
    if not media_path.exists():
        raise ValidationError(f"Media file does not exist: {media_path}", code="MEDIA_FILE_MISSING")

    ffprobe = get_ffprobe_executable()
    if ffprobe:
        cmd = [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout)
            fmt = data.get("format") or {}
            streams = data.get("streams") or []
            duration = float(fmt.get("duration") or 0.0)
            has_audio = any(s.get("codec_type") == "audio" for s in streams)
            has_video = any(s.get("codec_type") == "video" for s in streams)
            return MediaProbeResult(
                duration_seconds=duration,
                has_audio=has_audio,
                has_video=has_video,
                format_name=str(fmt.get("format_name") or "unknown"),
            )

    # Fallback using ffmpeg -i stderr metadata when ffprobe is unavailable
    ffmpeg = get_ffmpeg_executable()
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(media_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    stderr = proc.stderr or ""
    duration = 0.0
    match = DURATION_RE.search(stderr)
    if match:
        hrs, mins, secs = int(match.group(1)), int(match.group(2)), float(match.group(3))
        duration = hrs * 3600 + mins * 60 + secs

    has_video = bool(VIDEO_STREAM_RE.search(stderr))
    has_audio = bool(AUDIO_STREAM_RE.search(stderr))
    if not has_video and not has_audio:
        raise ValidationError(
            "Unable to detect valid audio or video streams in uploaded file.",
            code="INVALID_MEDIA_STREAM",
        )

    return MediaProbeResult(
        duration_seconds=round(duration, 3),
        has_audio=has_audio,
        has_video=has_video,
        format_name=media_path.suffix.lstrip(".") or "unknown",
    )
