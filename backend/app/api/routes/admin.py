from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.api_usage_log import APIUsageLog
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["Admin & API Usage"])

# Runtime quota overrides (initialized from Settings)
_QUOTA_OVERRIDES: dict[str, dict[str, int]] = {}


def _get_limits(provider: str) -> tuple[int, int]:
    settings = get_settings()
    defaults = {
        "gemini": (settings.GEMINI_DAILY_REQUEST_LIMIT, settings.GEMINI_DAILY_TOKEN_LIMIT),
        "openai": (settings.OPENAI_DAILY_REQUEST_LIMIT, settings.OPENAI_DAILY_TOKEN_LIMIT),
        "youtube": (settings.YOUTUBE_DAILY_REQUEST_LIMIT, 0),
        "translate": (5000, 0),
    }
    if provider in _QUOTA_OVERRIDES:
        ov = _QUOTA_OVERRIDES[provider]
        return ov["requests_limit_daily"], ov["tokens_limit_daily"]
    return defaults.get(provider, (1000, 0))


class QuotaLimitUpdate(BaseModel):
    provider: str = Field(pattern="^(gemini|openai|youtube|translate)$")
    requests_limit_daily: int = Field(ge=1, le=10_000_000)
    tokens_limit_daily: int = Field(ge=0, le=1_000_000_000)


@router.get("/api-usage")
def get_api_usage_summary(
    limit: int = Query(default=30, ge=1, le=200),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return used, remaining, and recent call logs for Gemini, OpenAI, YouTube, and Translate APIs."""
    settings = get_settings()
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    configured_map = {
        "gemini": bool(settings.GEMINI_API_KEY.strip()),
        "openai": bool(settings.OPENAI_API_KEY.strip()),
        "youtube": bool(settings.YOUTUBE_API_KEY.strip()),
        "translate": True,
    }

    providers_summary = []
    for prov in ("gemini", "openai", "youtube", "translate"):
        req_limit, tok_limit = _get_limits(prov)

        today_row = (
            db.query(
                func.coalesce(func.sum(APIUsageLog.requests_count), 0),
                func.coalesce(func.sum(APIUsageLog.input_tokens), 0),
                func.coalesce(func.sum(APIUsageLog.output_tokens), 0),
                func.coalesce(func.sum(APIUsageLog.total_tokens), 0),
            )
            .filter(APIUsageLog.provider == prov, APIUsageLog.created_at >= today_start)
            .first()
        )
        all_row = (
            db.query(
                func.coalesce(func.sum(APIUsageLog.requests_count), 0),
                func.coalesce(func.sum(APIUsageLog.total_tokens), 0),
            )
            .filter(APIUsageLog.provider == prov)
            .first()
        )
        error_count = (
            db.query(func.count(APIUsageLog.id))
            .filter(
                APIUsageLog.provider == prov,
                APIUsageLog.created_at >= today_start,
                APIUsageLog.status != "success",
            )
            .scalar()
            or 0
        )

        req_used = int(today_row[0]) if today_row else 0
        in_tok = int(today_row[1]) if today_row else 0
        out_tok = int(today_row[2]) if today_row else 0
        tok_used = int(today_row[3]) if today_row else 0

        req_remaining = max(0, req_limit - req_used)
        tok_remaining = max(0, tok_limit - tok_used) if tok_limit > 0 else None

        providers_summary.append(
            {
                "provider": prov,
                "configured": configured_map[prov],
                "requests_used_today": req_used,
                "requests_limit_daily": req_limit,
                "requests_remaining_today": req_remaining,
                "input_tokens_today": in_tok,
                "output_tokens_today": out_tok,
                "tokens_used_today": tok_used,
                "tokens_limit_daily": tok_limit,
                "tokens_remaining_today": tok_remaining,
                "total_requests_all_time": int(all_row[0]) if all_row else 0,
                "total_tokens_all_time": int(all_row[1]) if all_row else 0,
                "errors_today": int(error_count),
            }
        )

    recent_rows = (
        db.query(APIUsageLog)
        .order_by(APIUsageLog.created_at.desc())
        .limit(limit)
        .all()
    )
    recent_logs = [
        {
            "id": r.id,
            "provider": r.provider,
            "model_name": r.model_name,
            "operation": r.operation,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "total_tokens": r.total_tokens,
            "status": r.status,
            "error_detail": r.error_detail,
            "created_at": r.created_at,
        }
        for r in recent_rows
    ]

    return {
        "note": (
            "Usage is tracked locally from every API call made by VideoMind AI. "
            "Remaining quota is calculated against your configured daily limits (adjustable below)."
        ),
        "providers": providers_summary,
        "recent_logs": recent_logs,
    }


@router.put("/api-limits")
def update_api_quota_limits(
    payload: QuotaLimitUpdate,
    _current_user: User = Depends(get_current_user),
) -> dict:
    _QUOTA_OVERRIDES[payload.provider] = {
        "requests_limit_daily": payload.requests_limit_daily,
        "tokens_limit_daily": payload.tokens_limit_daily,
    }
    return {
        "provider": payload.provider,
        "requests_limit_daily": payload.requests_limit_daily,
        "tokens_limit_daily": payload.tokens_limit_daily,
    }


class AIRoutingUpdate(BaseModel):
    primary_provider: Optional[str] = Field(default=None)
    gemini_model: Optional[str] = Field(default=None)
    openai_model: Optional[str] = Field(default=None)


@router.get("/ai-routing")
def get_ai_routing(
    _current_user: User = Depends(get_current_user),
) -> dict:
    from app.services.ai.llm_client import get_ai_routing_config

    settings = get_settings()
    return {
        **get_ai_routing_config(),
        "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
        "openai_configured": bool(settings.OPENAI_API_KEY.strip()),
    }


@router.put("/ai-routing")
def update_ai_routing(
    payload: AIRoutingUpdate,
    _current_user: User = Depends(get_current_user),
) -> dict:
    from app.services.ai.llm_client import update_ai_routing_config

    settings = get_settings()
    updated = update_ai_routing_config(
        primary_provider=payload.primary_provider,
        gemini_model=payload.gemini_model,
        openai_model=payload.openai_model,
    )
    return {
        **updated,
        "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
        "openai_configured": bool(settings.OPENAI_API_KEY.strip()),
    }


@router.post("/test-apis")
def test_both_ai_apis(
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Run a tiny live connectivity check on both Gemini and OpenAI APIs."""
    import time
    import httpx
    from app.services.ai.llm_client import get_ai_routing_config

    settings = get_settings()
    cfg = get_ai_routing_config()

    # 1. Test Gemini
    gemini_res: dict = {
        "configured": bool(settings.GEMINI_API_KEY.strip()),
        "working": False,
        "model": cfg["gemini_model"],
        "latency_ms": None,
        "detail": "GEMINI_API_KEY not set",
    }
    if settings.GEMINI_API_KEY.strip():
        t0 = time.time()
        try:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['gemini_model']}:generateContent",
                params={"key": settings.GEMINI_API_KEY.strip()},
                json={"contents": [{"parts": [{"text": "Reply with OK"}]}]},
                timeout=10.0,
            )
            gemini_res["latency_ms"] = round((time.time() - t0) * 1000)
            if r.status_code == 200:
                gemini_res["working"] = True
                gemini_res["detail"] = "Connected & responding normally"
            else:
                gemini_res["detail"] = f"HTTP {r.status_code}: {r.text[:160]}"
        except Exception as exc:
            gemini_res["latency_ms"] = round((time.time() - t0) * 1000)
            gemini_res["detail"] = str(exc)

    # 2. Test OpenAI
    openai_res: dict = {
        "configured": bool(settings.OPENAI_API_KEY.strip()),
        "working": False,
        "model": cfg["openai_model"],
        "latency_ms": None,
        "detail": "OPENAI_API_KEY not set",
    }
    if settings.OPENAI_API_KEY.strip():
        t0 = time.time()
        try:
            r = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": cfg["openai_model"],
                    "messages": [{"role": "user", "content": "Reply with OK"}],
                    "max_tokens": 5,
                },
                timeout=10.0,
            )
            openai_res["latency_ms"] = round((time.time() - t0) * 1000)
            if r.status_code == 200:
                openai_res["working"] = True
                openai_res["detail"] = "Connected & responding normally"
            else:
                openai_res["detail"] = f"HTTP {r.status_code}: {r.text[:160]}"
        except Exception as exc:
            openai_res["latency_ms"] = round((time.time() - t0) * 1000)
            openai_res["detail"] = str(exc)

    return {"gemini": gemini_res, "openai": openai_res}
