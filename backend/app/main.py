from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import admin, analysis, auth, chat, code_visuals, exports, files, health, jobs, preferences, projects, videos
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.exceptions import VideoMindError
from app.core.rate_limit import SlidingWindowRateLimiter

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure database tables exist in dev/local setups (Alembic manages schema migrations in prod)
    Base.metadata.create_all(bind=engine)
    settings.storage_root_path.mkdir(parents=True, exist_ok=True)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description=f"{settings.APP_TAGLINE} — Long-duration YouTube & authorized media processing API",
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(SlidingWindowRateLimiter, max_requests_per_minute=300)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(VideoMindError)
    async def videomind_exception_handler(_request: Request, exc: VideoMindError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    prefix = settings.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(preferences.router, prefix=prefix)
    app.include_router(projects.router, prefix=prefix)
    app.include_router(videos.router, prefix=prefix)
    app.include_router(analysis.router, prefix=prefix)
    app.include_router(code_visuals.router, prefix=prefix)
    app.include_router(chat.router, prefix=prefix)
    app.include_router(exports.router, prefix=prefix)
    app.include_router(jobs.router, prefix=prefix)
    app.include_router(files.router, prefix=prefix)

    return app


app = create_app()
