import html
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional
from xml.etree import ElementTree

import httpx

from app.core.config import get_settings
from app.core.exceptions import VideoUnavailableError
from app.services.usage_tracker import record_api_usage

ISO8601_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?$"
)
PLAYER_RESPONSE_RE = re.compile(r"ytInitialPlayerResponse\s*=\s*(\{.+?\})\s*;", re.DOTALL)


def parse_iso8601_duration(duration_str: str) -> float:
    """Parse YouTube Data API v3 ISO-8601 duration strings like PT10H15M30S into seconds."""
    if not duration_str:
        return 0.0
    match = ISO8601_DURATION_RE.match(duration_str.strip())
    if not match:
        return 0.0
    days = float(match.group("days") or 0)
    hours = float(match.group("hours") or 0)
    minutes = float(match.group("minutes") or 0)
    seconds = float(match.group("seconds") or 0)
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


@dataclass
class CaptionTrackInfo:
    language_code: str
    language_name: str
    is_auto_generated: bool = False
    base_url: Optional[str] = None

    def to_dict(self, include_url: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "language_code": self.language_code,
            "language_name": self.language_name,
            "is_auto_generated": self.is_auto_generated,
        }
        if include_url and self.base_url:
            payload["base_url"] = self.base_url
        return payload


@dataclass
class YouTubeMetadataResult:
    video_id: str
    canonical_url: str
    title: str
    channel_name: Optional[str] = None
    channel_id: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_seconds: float = 0.0
    original_language: Optional[str] = None
    available_captions: list[CaptionTrackInfo] = field(default_factory=list)
    media_access_status: str = "pending"
    access_restriction_reason: Optional[str] = None
    requires_authorized_upload: bool = False
    raw_source: str = "oembed_and_player"


def _extract_balanced_json(text: str, start_idx: int) -> Optional[str]:
    """Extract balanced JSON object starting at text[start_idx] == '{'."""
    depth = 0
    in_string = False
    escape = False
    for idx in range(start_idx, len(text)):
        ch = text[idx]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start_idx : idx + 1]
    return None


def _parse_player_response_from_html(page_html: str) -> Optional[dict[str, Any]]:
    marker = "ytInitialPlayerResponse"
    pos = page_html.find(marker)
    if pos == -1:
        return None
    brace_pos = page_html.find("{", pos)
    if brace_pos == -1:
        return None
    blob = _extract_balanced_json(page_html, brace_pos)
    if not blob:
        return None
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        return None


def fetch_youtube_metadata(video_id: str, canonical_url: str, timeout_seconds: float = 15.0) -> YouTubeMetadataResult:
    """
    Retrieve YouTube metadata respectfully using:
    1. Official YouTube Data API v3 (when YOUTUBE_API_KEY is configured).
    2. Official YouTube oEmbed endpoint + public watch page metadata inspection.
    Handles unavailable, private, removed, and access-restricted videos cleanly.
    """
    settings = get_settings()
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    with httpx.Client(timeout=timeout_seconds, follow_redirects=True, headers=headers) as client:
        api_result: Optional[YouTubeMetadataResult] = None
        if settings.YOUTUBE_API_KEY:
            api_result = _fetch_via_data_api_v3(client, video_id, canonical_url, settings.YOUTUBE_API_KEY)

        oembed_data = _fetch_oembed(client, canonical_url)
        player_data = _fetch_watch_player_response(client, canonical_url)

        if api_result is not None:
            # Enrich captions base_url from public player response if available
            if player_data and not api_result.available_captions:
                api_result.available_captions = _extract_captions_from_player(player_data)
            return api_result

        if player_data:
            return _build_result_from_player_and_oembed(video_id, canonical_url, player_data, oembed_data)

        if oembed_data:
            # oEmbed succeeded, meaning video exists and is embeddable, even if watch HTML was rate-limited
            return YouTubeMetadataResult(
                video_id=video_id,
                canonical_url=canonical_url,
                title=oembed_data.get("title") or f"YouTube Video {video_id}",
                channel_name=oembed_data.get("author_name"),
                thumbnail_url=oembed_data.get("thumbnail_url")
                or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
                duration_seconds=0.0,
                original_language=None,
                available_captions=[],
                media_access_status="restricted_upload_required",
                access_restriction_reason=(
                    "YouTube media streams require authorized upload for raw audio/frame extraction "
                    "unless public captions are available."
                ),
                requires_authorized_upload=True,
                raw_source="oembed",
            )

        raise VideoUnavailableError(
            "This YouTube video is unavailable, private, deleted, or blocked from public access.",
            code="VIDEO_UNAVAILABLE",
            details={"video_id": video_id, "url": canonical_url},
        )


def _fetch_via_data_api_v3(
    client: httpx.Client,
    video_id: str,
    canonical_url: str,
    api_key: str,
) -> Optional[YouTubeMetadataResult]:
    resp = client.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={
            "part": "snippet,contentDetails,status",
            "id": video_id,
            "key": api_key,
        },
    )
    if resp.status_code != 200:
        record_api_usage("youtube", "data-api-v3", "metadata", status="rate_limited" if resp.status_code == 403 else "error", error_detail=f"HTTP {resp.status_code}")
        return None
    record_api_usage("youtube", "data-api-v3", "metadata", status="success")
    payload = resp.json()
    items = payload.get("items") or []
    if not items:
        raise VideoUnavailableError(
            "YouTube video not found or is private according to YouTube Data API.",
            code="VIDEO_NOT_FOUND",
            details={"video_id": video_id},
        )
    item = items[0]
    snippet = item.get("snippet") or {}
    content_details = item.get("contentDetails") or {}
    status_info = item.get("status") or {}

    if status_info.get("privacyStatus") == "private":
        raise VideoUnavailableError(
            "This YouTube video is private and cannot be accessed.",
            code="VIDEO_PRIVATE",
            details={"video_id": video_id},
        )

    thumbs = snippet.get("thumbnails") or {}
    thumb_url = (
        (thumbs.get("maxres") or {}).get("url")
        or (thumbs.get("high") or {}).get("url")
        or (thumbs.get("default") or {}).get("url")
        or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    )
    duration_seconds = parse_iso8601_duration(content_details.get("duration", ""))
    original_lang = snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage")

    captions: list[CaptionTrackInfo] = []
    cap_resp = client.get(
        "https://www.googleapis.com/youtube/v3/captions",
        params={"part": "snippet", "videoId": video_id, "key": api_key},
    )
    if cap_resp.status_code == 200:
        for cap_item in cap_resp.json().get("items") or []:
            cs = cap_item.get("snippet") or {}
            captions.append(
                CaptionTrackInfo(
                    language_code=cs.get("language", "unknown"),
                    language_name=cs.get("name") or cs.get("language", "Unknown"),
                    is_auto_generated=(cs.get("trackKind") == "ASR"),
                )
            )

    has_captions = len(captions) > 0 or content_details.get("caption") == "true"
    media_status = "captions_available" if has_captions else "restricted_upload_required"
    reason = (
        None
        if has_captions
        else "No public captions detected; upload an authorized video/audio copy to extract audio and frames."
    )

    return YouTubeMetadataResult(
        video_id=video_id,
        canonical_url=canonical_url,
        title=snippet.get("title") or f"YouTube Video {video_id}",
        channel_name=snippet.get("channelTitle"),
        channel_id=snippet.get("channelId"),
        thumbnail_url=thumb_url,
        duration_seconds=duration_seconds,
        original_language=original_lang,
        available_captions=captions,
        media_access_status=media_status,
        access_restriction_reason=reason,
        requires_authorized_upload=not has_captions,
        raw_source="youtube_data_api_v3",
    )


def _fetch_oembed(client: httpx.Client, canonical_url: str) -> Optional[dict[str, Any]]:
    try:
        resp = client.get(
            "https://www.youtube.com/oembed",
            params={"url": canonical_url, "format": "json"},
        )
        if resp.status_code == 200:
            return resp.json()
    except httpx.HTTPError:
        return None
    return None


def _fetch_watch_player_response(client: httpx.Client, canonical_url: str) -> Optional[dict[str, Any]]:
    try:
        resp = client.get(canonical_url)
        if resp.status_code != 200:
            return None
        return _parse_player_response_from_html(resp.text)
    except httpx.HTTPError:
        return None


def _extract_captions_from_player(player_data: dict[str, Any]) -> list[CaptionTrackInfo]:
    renderer = (
        (player_data.get("captions") or {}).get("playerCaptionsTracklistRenderer") or {}
    )
    tracks = renderer.get("captionTracks") or []
    result: list[CaptionTrackInfo] = []
    for track in tracks:
        lang_code = track.get("languageCode") or "unknown"
        name_obj = track.get("name") or {}
        lang_name = (
            name_obj.get("simpleText")
            or "".join(run.get("text", "") for run in name_obj.get("runs", []))
            or lang_code
        )
        result.append(
            CaptionTrackInfo(
                language_code=lang_code,
                language_name=lang_name,
                is_auto_generated=(track.get("kind") == "asr"),
                base_url=track.get("baseUrl"),
            )
        )
    return result


def _build_result_from_player_and_oembed(
    video_id: str,
    canonical_url: str,
    player_data: dict[str, Any],
    oembed_data: Optional[dict[str, Any]],
) -> YouTubeMetadataResult:
    playability = player_data.get("playabilityStatus") or {}
    play_status = playability.get("status", "OK")

    if play_status in {"ERROR", "UNPLAYABLE"} and not oembed_data:
        reason = playability.get("reason") or "Video is unavailable or removed."
        raise VideoUnavailableError(
            reason,
            code="VIDEO_UNAVAILABLE",
            details={"video_id": video_id, "playability_status": play_status},
        )

    details = player_data.get("videoDetails") or {}
    captions = _extract_captions_from_player(player_data)

    thumbs = (details.get("thumbnail") or {}).get("thumbnails") or []
    best_thumb = thumbs[-1].get("url") if thumbs else None
    if not best_thumb and oembed_data:
        best_thumb = oembed_data.get("thumbnail_url")
    if not best_thumb:
        best_thumb = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

    duration_seconds = float(details.get("lengthSeconds") or 0.0)

    # Detect original language from audio tracks or caption default
    original_lang: Optional[str] = None
    for track in captions:
        if not track.is_auto_generated:
            original_lang = track.language_code
            break
    if not original_lang and captions:
        original_lang = captions[0].language_code

    is_restricted = play_status in {"LOGIN_REQUIRED", "UNPLAYABLE", "CONTENT_CHECK_REQUIRED"}
    if is_restricted:
        media_status = "restricted_upload_required"
        restriction_reason = playability.get("reason") or (
            "YouTube restricts direct access to this video. Please upload an authorized copy."
        )
    elif captions:
        media_status = "captions_available"
        restriction_reason = None
    else:
        media_status = "restricted_upload_required"
        restriction_reason = (
            "No public caption track found; upload an authorized video/audio file for audio & frame extraction."
        )

    return YouTubeMetadataResult(
        video_id=video_id,
        canonical_url=canonical_url,
        title=details.get("title") or (oembed_data or {}).get("title") or f"YouTube Video {video_id}",
        channel_name=details.get("author") or (oembed_data or {}).get("author_name"),
        channel_id=details.get("channelId"),
        thumbnail_url=best_thumb,
        duration_seconds=duration_seconds,
        original_language=original_lang,
        available_captions=captions,
        media_access_status=media_status,
        access_restriction_reason=restriction_reason,
        requires_authorized_upload=(media_status == "restricted_upload_required"),
        raw_source="youtube_player_metadata",
    )


def fetch_public_caption_cues(
    base_url: str,
    timeout_seconds: float = 15.0,
    video_id: Optional[str] = None,
    language_code: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Fetch public YouTube caption cues using youtube-transcript-api first (most reliable),
    falling back to timedtext XML URL when needed.
    """
    if video_id:
        try:
            from youtube_transcript_api import YouTubeTranscriptApi

            ytt = YouTubeTranscriptApi()
            langs = [l for l in [language_code, "en", "hi", "mr"] if l]
            try:
                fetched = ytt.fetch(video_id, languages=langs)
            except Exception:
                transcript_list = ytt.list(video_id)
                first_tr = next(iter(transcript_list), None)
                fetched = first_tr.fetch() if first_tr else []

            cues: list[dict[str, Any]] = []
            for item in fetched:
                start = float(getattr(item, "start", 0.0))
                dur = float(getattr(item, "duration", 0.0))
                text = html.unescape(str(getattr(item, "text", ""))).replace("\n", " ").strip()
                if text:
                    cues.append(
                        {
                            "start_seconds": round(start, 3),
                            "end_seconds": round(start + dur, 3),
                            "text": text,
                        }
                    )
            if cues:
                return cues
        except Exception:
            pass

    if not base_url:
        return []
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            )
        }
        with httpx.Client(timeout=timeout_seconds, follow_redirects=True, headers=headers) as client:
            resp = client.get(base_url)
            if resp.status_code != 200 or not resp.text.strip():
                return []
            root = ElementTree.fromstring(resp.text)
            cues = []
            for elem in root.findall(".//text"):
                start = float(elem.attrib.get("start", "0") or 0.0)
                dur = float(elem.attrib.get("dur", "0") or 0.0)
                text = html.unescape("".join(elem.itertext())).replace("\n", " ").strip()
                if text:
                    cues.append(
                        {
                            "start_seconds": round(start, 3),
                            "end_seconds": round(start + dur, 3),
                            "text": text,
                        }
                    )
            return cues
    except Exception:
        return []
