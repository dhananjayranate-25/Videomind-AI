from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.services.media_tools import get_ffmpeg_executable

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    ffmpeg_ok = False
    ffmpeg_path = None
    try:
        ffmpeg_path = get_ffmpeg_executable()
        ffmpeg_ok = True
    except Exception:
        ffmpeg_ok = False

    redis_ok = False
    try:
        import redis

        r = redis.from_url(settings.REDIS_URL, socket_connect_timeout=1.0)
        redis_ok = bool(r.ping())
    except Exception:
        redis_ok = False

    return {
        "status": "ok" if db_ok and ffmpeg_ok else "degraded",
        "app": settings.APP_NAME,
        "tagline": settings.APP_TAGLINE,
        "version": settings.APP_VERSION,
        "checks": {
            "database": db_ok,
            "ffmpeg": ffmpeg_ok,
            "ffmpeg_path": ffmpeg_path,
            "redis": redis_ok,
            "storage_backend": settings.STORAGE_BACKEND,
            "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
            "openai_configured": bool(settings.OPENAI_API_KEY.strip()),
        },
    }
