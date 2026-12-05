import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

from app.core.exceptions import ValidationError

YOUTUBE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{11}$")
ALLOWED_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}

ALLOWED_UPLOAD_EXTENSIONS = {
    ".mp4",
    ".mkv",
    ".webm",
    ".mov",
    ".avi",
    ".m4v",
    ".mp3",
    ".wav",
    ".m4a",
    ".flac",
    ".ogg",
    ".aac",
}

ALLOWED_UPLOAD_MIME_PREFIXES = ("video/", "audio/")


@dataclass(frozen=True)
class ValidatedYouTubeURL:
    video_id: str
    canonical_url: str
    original_url: str


def validate_youtube_url(raw_url: str) -> ValidatedYouTubeURL:
    """Validate a YouTube video URL and extract its canonical 11-character video ID."""
    url = (raw_url or "").strip()
    if not url:
        raise ValidationError("Please provide a YouTube URL.", code="EMPTY_URL")

    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_YOUTUBE_HOSTS:
        raise ValidationError(
            "URL must be a valid YouTube link (youtube.com or youtu.be).",
            code="INVALID_YOUTUBE_DOMAIN",
            details={"host": host},
        )

    video_id: Optional[str] = None
    path_parts = [part for part in parsed.path.split("/") if part]

    if host in {"youtu.be", "www.youtu.be"}:
        if path_parts:
            video_id = path_parts[0]
    else:
        if parsed.path == "/watch" or (path_parts and path_parts[0] == "watch"):
            query = parse_qs(parsed.query)
            video_id = query.get("v", [None])[0]
        elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live", "v"}:
            video_id = path_parts[1]

    if not video_id or not YOUTUBE_ID_PATTERN.match(video_id):
        raise ValidationError(
            "Could not extract a valid 11-character YouTube video ID from the URL.",
            code="INVALID_YOUTUBE_VIDEO_ID",
            details={"url": raw_url},
        )

    return ValidatedYouTubeURL(
        video_id=video_id,
        canonical_url=f"https://www.youtube.com/watch?v={video_id}",
        original_url=raw_url.strip(),
    )


def validate_uploaded_media_file(
    filename: str,
    content_type: Optional[str],
    size_bytes: Optional[int],
    max_size_mb: int = 4096,
    authorization_confirmed: bool = False,
) -> str:
    """Validate uploaded video/audio filename, MIME type, size, and user authorization."""
    if not authorization_confirmed:
        raise ValidationError(
            "You must confirm that you own or have explicit authorization to process this media file.",
            code="AUTHORIZATION_REQUIRED",
        )

    safe_name = Path(filename or "").name
    if not safe_name:
        raise ValidationError("Uploaded file must include a filename.", code="MISSING_FILENAME")

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError(
            f"Unsupported media extension '{ext}'. Supported: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}",
            code="UNSUPPORTED_MEDIA_FORMAT",
        )

    if content_type and content_type != "application/octet-stream":
        if not content_type.startswith(ALLOWED_UPLOAD_MIME_PREFIXES):
            raise ValidationError(
                f"Unsupported MIME type '{content_type}'. Upload a video or audio file.",
                code="UNSUPPORTED_MIME_TYPE",
            )

    if size_bytes is not None and size_bytes > max_size_mb * 1024 * 1024:
        raise ValidationError(
            f"File exceeds maximum allowed size of {max_size_mb} MB.",
            code="FILE_TOO_LARGE",
        )

    return safe_name
