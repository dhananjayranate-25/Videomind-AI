import base64
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import httpx

from app.core.config import get_settings
from app.services.usage_tracker import record_api_usage
from app.services.video.timestamps import format_timestamp

SPEAKER_PREFIX_RE = re.compile(r"^(?P<speaker>[A-Za-z][A-Za-z0-9 _-]{1,28}):\s+(?P<body>.+)$")
UNCLEAR_MARKERS_RE = re.compile(r"\[(?:inaudible|unclear|crosstalk|music|noise|applause)\]", re.IGNORECASE)
TECH_TERM_RE = re.compile(
    r"\b(?:[A-Z]{2,}[A-Z0-9_]*|[A-Za-z]+\(\)|[a-z]+[A-Z][A-Za-z0-9]*|[A-Z][a-z]+[A-Z][A-Za-z0-9]*|O\([^)]+\))\b"
)


@dataclass
class UtteranceItem:
    segment_index: int
    start_seconds: float
    end_seconds: float
    start_timestamp: str
    end_timestamp: str
    speaker_label: str
    original_text: str
    is_unclear: bool = False
    confidence: float = 0.95
    technical_terms: list[str] = field(default_factory=list)


def extract_technical_terms(text: str) -> list[str]:
    """Extract programming identifiers, acronyms, function calls, and complexity expressions."""
    found = TECH_TERM_RE.findall(text or "")
    seen: set[str] = set()
    ordered: list[str] = []
    for item in found:
        if item not in seen and len(item) >= 2:
            seen.add(item)
            ordered.append(item)
    return ordered[:25]


def _parse_speaker_and_clarity(raw_text: str, base_confidence: float = 0.95) -> tuple[str, str, bool, float]:
    text = (raw_text or "").strip()
    speaker = "Instructor"
    match = SPEAKER_PREFIX_RE.match(text)
    if match:
        speaker = match.group("speaker").strip()
        text = match.group("body").strip()

    is_unclear = bool(UNCLEAR_MARKERS_RE.search(text)) or base_confidence < 0.55
    confidence = min(base_confidence, 0.45) if is_unclear else base_confidence
    return speaker, text, is_unclear, round(confidence, 3)


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?।])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def transcribe_audio_chunk_with_whisper(
    audio_path: Path,
    segment_index: int,
    segment_start_seconds: float,
    segment_end_seconds: float,
    language_hint: Optional[str] = None,
) -> Optional[list[UtteranceItem]]:
    """
    Transcribe one audio chunk using OpenAI Whisper API when OPENAI_API_KEY is configured,
    or Gemini 2.0 Flash audio understanding when GEMINI_API_KEY is configured.
    Returns None if no API key is configured or if transcription falls back to captions.
    """
    settings = get_settings()
    api_key = settings.OPENAI_API_KEY.strip()
    if not api_key:
        return transcribe_audio_chunk_with_gemini(
            audio_path=audio_path,
            segment_index=segment_index,
            segment_start_seconds=segment_start_seconds,
            segment_end_seconds=segment_end_seconds,
            language_hint=language_hint,
        )
    if not audio_path.exists():
        return None

    try:
        with open(audio_path, "rb") as fh:
            files = {"file": (audio_path.name, fh, "audio/wav")}
            data: dict[str, Any] = {
                "model": settings.WHISPER_MODEL,
                "response_format": "verbose_json",
                "timestamp_granularities[]": "segment",
            }
            if language_hint and len(language_hint) == 2:
                data["language"] = language_hint

            with httpx.Client(timeout=120.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    data=data,
                    files=files,
                )
        if resp.status_code != 200:
            record_api_usage("openai", settings.WHISPER_MODEL, "audio_stt", status="rate_limited" if resp.status_code == 429 else "error", error_detail=f"HTTP {resp.status_code}")
            return None

        record_api_usage("openai", settings.WHISPER_MODEL, "audio_stt", status="success")

        payload = resp.json()
        raw_segments = payload.get("segments") or []
        utterances: list[UtteranceItem] = []
        if not raw_segments and payload.get("text"):
            raw_segments = [{"start": 0.0, "end": max(1.0, segment_end_seconds - segment_start_seconds), "text": payload["text"]}]

        for seg in raw_segments:
            rel_start = float(seg.get("start", 0.0))
            rel_end = float(seg.get("end", rel_start + 1.0))
            abs_start = round(segment_start_seconds + rel_start, 3)
            abs_end = round(min(segment_end_seconds, segment_start_seconds + rel_end), 3)
            avg_logprob = float(seg.get("avg_logprob", -0.2))
            conf = max(0.2, min(0.99, 1.0 + avg_logprob * 0.35))
            speaker, clean_text, is_unclear, final_conf = _parse_speaker_and_clarity(
                seg.get("text", ""), base_confidence=conf
            )
            if not clean_text:
                continue
            utterances.append(
                UtteranceItem(
                    segment_index=segment_index,
                    start_seconds=abs_start,
                    end_seconds=max(abs_start, abs_end),
                    start_timestamp=format_timestamp(abs_start),
                    end_timestamp=format_timestamp(max(abs_start, abs_end)),
                    speaker_label=speaker,
                    original_text=clean_text,
                    is_unclear=is_unclear,
                    confidence=final_conf,
                    technical_terms=extract_technical_terms(clean_text),
                )
            )
        return utterances
    except Exception:
        return None


def transcribe_audio_chunk_with_gemini(
    audio_path: Path,
    segment_index: int,
    segment_start_seconds: float,
    segment_end_seconds: float,
    language_hint: Optional[str] = None,
) -> Optional[list[UtteranceItem]]:
    """Transcribe one audio chunk using Gemini 2.0 Flash when GEMINI_API_KEY is configured."""
    settings = get_settings()
    gemini_key = settings.GEMINI_API_KEY.strip()
    if not gemini_key or not audio_path.exists():
        return None

    try:
        audio_b64 = base64.b64encode(audio_path.read_bytes()).decode("ascii")
        chunk_dur = max(1.0, segment_end_seconds - segment_start_seconds)
        hint_note = f" Spoken language hint: {language_hint}." if language_hint else ""
        prompt = (
            f"Transcribe every spoken sentence in this audio segment word-for-word.{hint_note} "
            'Return JSON: {"segments": [{"start": 0.0, "end": 5.0, "text": "..."}]}.'
        )
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent",
                params={"key": gemini_key},
                json={
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt},
                                {"inline_data": {"mime_type": "audio/wav", "data": audio_b64}},
                            ]
                        }
                    ],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
        if resp.status_code != 200:
            record_api_usage("gemini", "gemini-3.1-flash-lite", "audio_stt", status="rate_limited" if resp.status_code == 429 else "error", error_detail=f"HTTP {resp.status_code}")
            return None

        body = resp.json()
        um = body.get("usageMetadata") or {}
        record_api_usage(
            provider="gemini",
            model_name="gemini-3.1-flash-lite",
            operation="audio_stt",
            input_tokens=int(um.get("promptTokenCount", 0)),
            output_tokens=int(um.get("candidatesTokenCount", 0)),
            total_tokens=int(um.get("totalTokenCount", 0)),
            status="success",
        )
        raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
        payload = json.loads(raw_text)
        raw_segments = payload.get("segments") or []
        utterances: list[UtteranceItem] = []
        for seg in raw_segments:
            rel_start = max(0.0, float(seg.get("start", 0.0)))
            rel_end = min(chunk_dur, float(seg.get("end", rel_start + 2.0)))
            abs_start = round(segment_start_seconds + rel_start, 3)
            abs_end = round(max(abs_start, segment_start_seconds + rel_end), 3)
            speaker, clean_text, is_unclear, conf = _parse_speaker_and_clarity(str(seg.get("text", "")))
            if not clean_text:
                continue
            utterances.append(
                UtteranceItem(
                    segment_index=segment_index,
                    start_seconds=abs_start,
                    end_seconds=abs_end,
                    start_timestamp=format_timestamp(abs_start),
                    end_timestamp=format_timestamp(abs_end),
                    speaker_label=speaker,
                    original_text=clean_text,
                    is_unclear=is_unclear,
                    confidence=conf,
                    technical_terms=extract_technical_terms(clean_text),
                )
            )
        return utterances or None
    except Exception:
        return None


def transcribe_segment_from_text_or_captions(
    segment_index: int,
    segment_start_seconds: float,
    segment_end_seconds: float,
    caption_excerpt: Optional[str],
    cues_in_window: Optional[list[dict[str, Any]]] = None,
) -> list[UtteranceItem]:
    """
    Build word-to-word chronological UtteranceItems from caption cues or segment excerpt
    when audio Whisper transcription is unavailable or unneeded.
    """
    utterances: list[UtteranceItem] = []

    if cues_in_window:
        # Merge tiny 2-3s caption fragments into complete sentences (~220 chars) without dropping a single word
        merged_cues: list[dict[str, Any]] = []
        buf_text: list[str] = []
        buf_start: Optional[float] = None
        buf_end: float = segment_start_seconds

        for cue in cues_in_window:
            c_start = max(segment_start_seconds, float(cue.get("start_seconds", segment_start_seconds)))
            c_end = min(segment_end_seconds, float(cue.get("end_seconds", c_start + 2.0)))
            raw = str(cue.get("text", "")).strip()
            if not raw:
                continue
            if buf_start is None:
                buf_start = c_start
            buf_text.append(raw)
            buf_end = max(buf_end, c_end)
            joined = " ".join(buf_text)
            if len(joined) >= 220 or raw.endswith((".", "!", "?", "।")):
                merged_cues.append({"start_seconds": buf_start, "end_seconds": buf_end, "text": joined})
                buf_text = []
                buf_start = None
        if buf_text and buf_start is not None:
            merged_cues.append({"start_seconds": buf_start, "end_seconds": buf_end, "text": " ".join(buf_text)})

        for cue in merged_cues:
            c_start = max(segment_start_seconds, float(cue.get("start_seconds", segment_start_seconds)))
            c_end = min(segment_end_seconds, float(cue.get("end_seconds", c_start + 2.0)))
            speaker, clean_text, is_unclear, conf = _parse_speaker_and_clarity(str(cue.get("text", "")))
            if not clean_text:
                continue
            utterances.append(
                UtteranceItem(
                    segment_index=segment_index,
                    start_seconds=round(c_start, 3),
                    end_seconds=round(max(c_start, c_end), 3),
                    start_timestamp=format_timestamp(c_start),
                    end_timestamp=format_timestamp(max(c_start, c_end)),
                    speaker_label=speaker,
                    original_text=clean_text,
                    is_unclear=is_unclear,
                    confidence=conf,
                    technical_terms=extract_technical_terms(clean_text),
                )
            )
        return utterances

    if caption_excerpt and caption_excerpt.strip():
        sentences = _split_sentences(caption_excerpt)
        total_dur = max(1.0, segment_end_seconds - segment_start_seconds)
        step = total_dur / max(1, len(sentences))
        for idx, sentence in enumerate(sentences):
            u_start = round(segment_start_seconds + idx * step, 3)
            u_end = round(min(segment_end_seconds, segment_start_seconds + (idx + 1) * step), 3)
            speaker, clean_text, is_unclear, conf = _parse_speaker_and_clarity(sentence)
            if not clean_text:
                continue
            utterances.append(
                UtteranceItem(
                    segment_index=segment_index,
                    start_seconds=u_start,
                    end_seconds=max(u_start, u_end),
                    start_timestamp=format_timestamp(u_start),
                    end_timestamp=format_timestamp(max(u_start, u_end)),
                    speaker_label=speaker,
                    original_text=clean_text,
                    is_unclear=is_unclear,
                    confidence=conf,
                    technical_terms=extract_technical_terms(clean_text),
                )
            )

    return utterances
