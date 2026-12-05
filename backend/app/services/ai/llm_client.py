import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

import httpx

from app.core.config import get_settings
from app.services.usage_tracker import record_api_usage

logger = logging.getLogger(__name__)
_OPENAI_QUOTA_EXHAUSTED_UNTIL: float = 0.0
_ROUTING_CONFIG_PATH = Path(__file__).resolve().parents[3] / ".ai_routing.json"

DEFAULT_AI_ROUTING: dict[str, str] = {
    "primary_provider": "gemini_first",
    "gemini_model": "gemini-3.1-flash-lite",
    "openai_model": "gpt-4o-mini",
}
_VALID_PROVIDERS = {"gemini_first", "openai_first", "gemini_only", "openai_only"}
_GEMINI_FALLBACK_ORDER = ("gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest")


def get_ai_routing_config() -> dict[str, str]:
    """Return persisted AI provider priority and model selection."""
    cfg = dict(DEFAULT_AI_ROUTING)
    try:
        if _ROUTING_CONFIG_PATH.exists():
            raw = json.loads(_ROUTING_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if raw.get("primary_provider") in _VALID_PROVIDERS:
                    cfg["primary_provider"] = raw["primary_provider"]
                if isinstance(raw.get("gemini_model"), str) and raw["gemini_model"].strip():
                    cfg["gemini_model"] = raw["gemini_model"].strip()
                if isinstance(raw.get("openai_model"), str) and raw["openai_model"].strip():
                    cfg["openai_model"] = raw["openai_model"].strip()
    except Exception:
        pass
    return cfg


def update_ai_routing_config(
    primary_provider: Optional[str] = None,
    gemini_model: Optional[str] = None,
    openai_model: Optional[str] = None,
) -> dict[str, str]:
    """Persist AI provider priority and model selection."""
    cfg = get_ai_routing_config()
    if primary_provider in _VALID_PROVIDERS:
        cfg["primary_provider"] = primary_provider
    if gemini_model and gemini_model.strip():
        cfg["gemini_model"] = gemini_model.strip()
    if openai_model and openai_model.strip():
        cfg["openai_model"] = openai_model.strip()
    _ROUTING_CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


def is_llm_configured() -> bool:
    settings = get_settings()
    return bool(settings.OPENAI_API_KEY.strip() or settings.GEMINI_API_KEY.strip())


def _call_openai_json(
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float,
) -> Optional[dict[str, Any]]:
    global _OPENAI_QUOTA_EXHAUSTED_UNTIL
    if not api_key or time.time() < _OPENAI_QUOTA_EXHAUSTED_UNTIL:
        return None
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model_name,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            if resp.status_code == 200:
                body = resp.json()
                usage = body.get("usage") or {}
                record_api_usage(
                    provider="openai",
                    model_name=model_name,
                    operation="llm_json",
                    input_tokens=int(usage.get("prompt_tokens", 0)),
                    output_tokens=int(usage.get("completion_tokens", 0)),
                    total_tokens=int(usage.get("total_tokens", 0)),
                    status="success",
                )
                return json.loads(body["choices"][0]["message"]["content"])
            if resp.status_code == 401 or (resp.status_code == 429 and "insufficient_quota" in resp.text):
                _OPENAI_QUOTA_EXHAUSTED_UNTIL = time.time() + 300.0
            record_api_usage(
                provider="openai",
                model_name=model_name,
                operation="llm_json",
                status="rate_limited" if resp.status_code == 429 else "error",
                error_detail=f"HTTP {resp.status_code}",
            )
    except Exception as exc:
        record_api_usage("openai", model_name, "llm_json", status="error", error_detail=str(exc))
        logger.warning("OpenAI JSON call (%s) failed: %s", model_name, exc)
    return None


def _call_gemini_json(
    api_key: str,
    preferred_model: str,
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float,
) -> Optional[dict[str, Any]]:
    if not api_key:
        return None
    models: list[str] = [preferred_model]
    for m in _GEMINI_FALLBACK_ORDER:
        if m not in models:
            models.append(m)
    gemini_timeout = min(max(timeout_seconds, 20.0), 30.0)
    for idx, model_name in enumerate(models[:2]):
        try:
            with httpx.Client(timeout=gemini_timeout) as client:
                resp = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                    params={"key": api_key},
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {"text": f"{system_prompt}\n\nReturn valid JSON only.\n\n{user_prompt}"}
                                ]
                            }
                        ],
                        "generationConfig": {
                            "temperature": 0.2,
                            "responseMimeType": "application/json",
                        },
                    },
                )
                if resp.status_code == 200:
                    body = resp.json()
                    um = body.get("usageMetadata") or {}
                    record_api_usage(
                        provider="gemini",
                        model_name=model_name,
                        operation="llm_json",
                        input_tokens=int(um.get("promptTokenCount", 0)),
                        output_tokens=int(um.get("candidatesTokenCount", 0)),
                        total_tokens=int(um.get("totalTokenCount", 0)),
                        status="success",
                    )
                    return json.loads(body["candidates"][0]["content"]["parts"][0]["text"])
                record_api_usage(
                    provider="gemini",
                    model_name=model_name,
                    operation="llm_json",
                    status="rate_limited" if resp.status_code == 429 else "error",
                    error_detail=f"HTTP {resp.status_code}",
                )
                if resp.status_code not in (404, 429, 500, 502, 503, 504):
                    break
                if idx == 0:
                    time.sleep(0.3)
        except Exception as exc:
            record_api_usage("gemini", model_name, "llm_json", status="error", error_detail=str(exc))
            logger.warning("Gemini JSON call (%s) failed: %s", model_name, exc)
    return None


def call_llm_json(
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float = 45.0,
) -> Optional[dict[str, Any]]:
    """Call the selected primary AI provider and auto-shift to the fallback provider on failure."""
    settings = get_settings()
    cfg = get_ai_routing_config()
    mode = cfg["primary_provider"]
    openai_key = settings.OPENAI_API_KEY.strip()
    gemini_key = settings.GEMINI_API_KEY.strip()

    if mode == "openai_only":
        return _call_openai_json(openai_key, cfg["openai_model"], system_prompt, user_prompt, timeout_seconds)
    if mode == "gemini_only":
        return _call_gemini_json(gemini_key, cfg["gemini_model"], system_prompt, user_prompt, timeout_seconds)
    if mode == "openai_first":
        res = _call_openai_json(openai_key, cfg["openai_model"], system_prompt, user_prompt, timeout_seconds)
        if res is not None:
            return res
        return _call_gemini_json(gemini_key, cfg["gemini_model"], system_prompt, user_prompt, timeout_seconds)

    # Default: gemini_first -> auto-shift to OpenAI if Gemini fails or times out
    res = _call_gemini_json(gemini_key, cfg["gemini_model"], system_prompt, user_prompt, timeout_seconds)
    if res is not None:
        return res
    return _call_openai_json(openai_key, cfg["openai_model"], system_prompt, user_prompt, timeout_seconds)
