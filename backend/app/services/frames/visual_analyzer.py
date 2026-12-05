import base64
import json
from pathlib import Path
from typing import Any, Optional

import httpx
from PIL import Image

from app.core.config import get_settings
from app.services.ai.translator import translate_structured_dict
from app.services.frames.ocr_service import extract_text_offline_ocr
from app.services.video.timestamps import format_timestamp


def compute_perceptual_hash(image_path: Path) -> Optional[str]:
    """Compute a 64-bit average perceptual hash (aHash) to avoid duplicate screenshots."""
    try:
        with Image.open(image_path) as img:
            gray = img.convert("L").resize((8, 8), Image.Resampling.LANCZOS)
            pixels = list(gray.getdata())
            avg = sum(pixels) / len(pixels)
            bits = "".join("1" if p >= avg else "0" for p in pixels)
            return f"{int(bits, 2):016x}"
    except Exception:
        return None


def hamming_distance_hex(h1: str, h2: str) -> int:
    try:
        return bin(int(h1, 16) ^ int(h2, 16)).count("1")
    except Exception:
        return 64


def _classify_category_from_context(speech_text: str, topic_name: str) -> str:
    combined = f"{topic_name} {speech_text}".lower()
    if any(k in combined for k in ("neural network", "input layer", "hidden layer", "output layer", "transformer", "attention")):
        return "neural_network"
    if any(k in combined for k in ("flowchart", "workflow", "pipeline", "step 1", "sequence")):
        return "flowchart"
    if any(k in combined for k in ("architecture", "diagram", "system design", "components")):
        return "diagram"
    if any(k in combined for k in ("chart", "graph", "plot", "accuracy", "loss curve", "benchmark")):
        return "chart_graph"
    if any(k in combined for k in ("table", "comparison", "matrix", "rows", "columns")):
        return "table"
    if any(k in combined for k in ("slide", "presentation", "ppt", "bullet")):
        return "ppt_slide"
    if any(k in combined for k in ("whiteboard", "sketch", "draw")):
        return "whiteboard"
    if any(k in combined for k in ("code", "ide", "function", "python", "java", "react", "terminal", "console")):
        return "ide_code"
    if any(k in combined for k in ("dashboard", "ui", "interface", "browser", "app")):
        return "software_ui"
    return "visual_scene"


def _default_components_for_category(category: str, topic_name: str, speech_text: str) -> list[dict[str, str]]:
    if category == "neural_network":
        return [
            {
                "component": "Input Layer",
                "explanation": "Receives raw input features (tokens, pixels, or numerical vectors) and passes them forward.",
            },
            {
                "component": "Hidden Layers",
                "explanation": "Applies learned weights, biases, and activation functions to extract hierarchical representations.",
            },
            {
                "component": "Output Layer",
                "explanation": "Produces final predictions, probabilities, or class scores from the transformed features.",
            },
            {
                "component": "Data Flow Arrows",
                "explanation": "Show forward propagation from Input -> Hidden -> Output (and backpropagation during training).",
            },
        ]
    if category in ("diagram", "flowchart"):
        return [
            {
                "component": "System Nodes / Blocks",
                "explanation": f"Represent the core functional modules discussed in `{topic_name}`.",
            },
            {
                "component": "Directional Arrows & Labels",
                "explanation": "Indicate data flow, control dependencies, and execution order between components.",
            },
        ]
    if category == "chart_graph":
        return [
            {
                "component": "Axes & Units",
                "explanation": "X-axis and Y-axis plot the independent variable against the measured performance metric.",
            },
            {
                "component": "Trend Lines / Bars",
                "explanation": "Visualize quantitative comparisons and trends highlighted by the instructor.",
            },
        ]
    return [
        {
            "component": "Primary Visual Region",
            "explanation": speech_text or f"Visual scene illustrating `{topic_name}`.",
        }
    ]


def _analyze_image_with_vlm(image_path: Path, speech_context: str) -> Optional[dict[str, Any]]:
    settings = get_settings()
    if not image_path.exists() or not (settings.OPENAI_API_KEY.strip() or settings.GEMINI_API_KEY.strip()):
        return None
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompt = (
        f"Analyze this educational video frame. Instructor speech context: '{speech_context[:400]}'. "
        "Return JSON: {\"title\": \"...\", \"visual_category\": \"neural_network|diagram|flowchart|chart_graph|table|ppt_slide|whiteboard|ide_code|software_ui|photo|visual_scene\", "
        "\"ocr_text\": \"...\", \"image_description\": \"...\", \"detailed_explanation\": \"...\", "
        "\"components\": [{\"component\": \"...\", \"explanation\": \"...\"}], \"labels_and_arrows\": \"...\"}."
    )

    if settings.OPENAI_API_KEY.strip():
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}"},
                    json={
                        "model": "gpt-4o-mini",
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                                ],
                            }
                        ],
                    },
                )
            if resp.status_code == 200:
                return json.loads(resp.json()["choices"][0]["message"]["content"])
        except Exception:
            pass

    if settings.GEMINI_API_KEY.strip():
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent",
                    params={"key": settings.GEMINI_API_KEY.strip()},
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {"text": prompt},
                                    {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                                ]
                            }
                        ],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
            if resp.status_code == 200:
                return json.loads(resp.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception:
            pass

    return None


def _should_include_category(category: str, options: dict[str, bool]) -> bool:
    if options.get("extract_all_visual_scenes"):
        return True
    if category == "ppt_slide" and options.get("extract_ppt_slides", True):
        return True
    if category in ("diagram", "flowchart", "neural_network", "whiteboard") and options.get("extract_diagrams", True):
        return True
    if category == "ide_code" and options.get("extract_programming_screenshots", True):
        return True
    if category in ("chart_graph", "table") and options.get("extract_charts_graphs", True):
        return True
    return options.get("extract_important_images", True)


def extract_and_explain_visuals(
    frame_records: list[dict[str, Any]],
    transcript_utterances: list[dict[str, Any]],
    chapters: list[dict[str, Any]],
    options: dict[str, bool],
    target_language: str = "en",
) -> list[dict[str, Any]]:
    """
    Deduplicate extracted video frames across the complete video, classify each visual,
    link to the aligned chapter & instructor speech, and generate multilingual explanations.
    """
    seen_hashes: list[str] = []
    visuals: list[dict[str, Any]] = []
    enable_explanation = options.get("enable_image_explanation", True)
    tgt = (target_language or "en").lower().split("-")[0]

    def _chapter_for_time(t: float) -> tuple[Optional[int], str]:
        for ch in chapters:
            if ch["start_seconds"] <= t <= ch["end_seconds"]:
                return ch["chapter_index"], ch["title"]
        return (0, chapters[0]["title"]) if chapters else (None, "Visual Scene")

    for frame in frame_records:
        t_sec = float(frame.get("timestamp_seconds", 0.0))
        ts = frame.get("timestamp_formatted") or format_timestamp(t_sec)
        local_path = Path(frame["local_path"]) if frame.get("local_path") else None

        # Perceptual hash deduplication (skip near-identical frames within Hamming distance <= 4)
        p_hash = compute_perceptual_hash(local_path) if local_path and local_path.exists() else None
        if p_hash and any(hamming_distance_hex(p_hash, prev) <= 4 for prev in seen_hashes):
            continue
        if p_hash:
            seen_hashes.append(p_hash)

        ch_idx, topic = _chapter_for_time(t_sec)
        speech = " ".join(
            u.get("original_text", "")
            for u in transcript_utterances
            if abs(float(u.get("start_seconds", 0.0)) - t_sec) <= 45.0
        ).strip()

        vlm = _analyze_image_with_vlm(local_path, speech) if (local_path and enable_explanation) else None
        ocr_text = vlm.get("ocr_text") if vlm else None
        if not ocr_text and local_path and enable_explanation:
            ocr_text = extract_text_offline_ocr(local_path)

        category = (vlm.get("visual_category") if vlm else None) or _classify_category_from_context(
            f"{speech} {ocr_text or ''}", topic
        )
        if not _should_include_category(category, options):
            continue

        fig_num = len(visuals) + 1
        title = (vlm.get("title") if vlm else None) or f"Figure {fig_num}: {topic} ({category.replace('_', ' ').title()})"

        if enable_explanation:
            explanation_data = {
                "image_title": title,
                "visual_category": category,
                "timestamp": ts,
                "topic_name": topic,
                "image_description": (vlm.get("image_description") if vlm else None)
                or f"Visual frame captured at {ts} illustrating `{topic}`.",
                "detailed_explanation": (vlm.get("detailed_explanation") if vlm else None)
                or (
                    f"This {category.replace('_', ' ')} at {ts} visually supports the instructor's discussion of `{topic}`. "
                    + (f"Instructor context: {speech}" if speech else "")
                ),
                "component_wise_explanation": (vlm.get("components") if vlm else None)
                or _default_components_for_category(category, topic, speech),
                "labels_and_arrows": (vlm.get("labels_and_arrows") if vlm else None)
                or "Directional arrows and labels map relationships between the displayed concepts.",
                "instructors_explanation": speech or "No spoken narration recorded within 45s of this frame.",
                "ai_additional_explanation": (
                    f"AI Visual Insight: Connect this {category.replace('_', ' ')} to Chapter {(ch_idx or 0) + 1} (`{topic}`) "
                    "for end-to-end conceptual recall."
                ),
            }
        else:
            explanation_data = {
                "image_title": title,
                "visual_category": category,
                "timestamp": ts,
                "topic_name": topic,
                "image_description": "Image explanation disabled by user preferences.",
            }

        translations: dict[str, Any] = {}
        if tgt != "en" and enable_explanation:
            translations[tgt] = translate_structured_dict(explanation_data, tgt, "en")

        visuals.append(
            {
                "figure_number": fig_num,
                "title": title,
                "visual_category": category,
                "timestamp_seconds": t_sec,
                "timestamp_formatted": ts,
                "chapter_index": ch_idx,
                "topic_name": topic,
                "image_storage_key": frame["storage_key"],
                "image_file_id": frame.get("file_id"),
                "perceptual_hash": p_hash,
                "ocr_text": ocr_text,
                "explanation_enabled": enable_explanation,
                "explanation_data": explanation_data,
                "translations": translations,
            }
        )

    return visuals
