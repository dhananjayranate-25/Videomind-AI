from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "VideoMind AI"
    APP_TAGLINE: str = "Watch Less. Understand Everything."
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    # Database (PostgreSQL in production, SQLite supported for isolated tests)
    DATABASE_URL: str = "sqlite:///./videomind_local.db"

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    CELERY_TASK_ALWAYS_EAGER: bool = False
    CELERY_FALLBACK_BACKGROUND_THREAD: bool = True

    # Auth / JWT
    SECRET_KEY: str = "dev-insecure-secret-key-replace-in-production-32chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # YouTube official API (optional; public metadata fallback also supported)
    YOUTUBE_API_KEY: str = ""

    # Optional AI / Speech-to-Text providers (local structured fallback when unset)
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    WHISPER_MODEL: str = "whisper-1"

    # Configurable Daily API Quota Limits (for Admin Usage & Remaining tracking)
    GEMINI_DAILY_REQUEST_LIMIT: int = 1500
    GEMINI_DAILY_TOKEN_LIMIT: int = 1000000
    OPENAI_DAILY_REQUEST_LIMIT: int = 500
    OPENAI_DAILY_TOKEN_LIMIT: int = 500000
    YOUTUBE_DAILY_REQUEST_LIMIT: int = 10000

    # Storage ("local" or "s3")
    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_ROOT: str = "./storage_data"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "videomind-media"
    S3_REGION: str = "us-east-1"

    # Long-duration video processing defaults (supports 10+ hour videos)
    DEFAULT_AUDIO_CHUNK_SECONDS: int = 300
    DEFAULT_FRAME_INTERVAL_SECONDS: int = 60
    DEFAULT_FRAME_SEGMENT_SECONDS: int = 300
    MAX_UPLOAD_SIZE_MB: int = 4096
    MAX_JOB_RETRIES: int = 3

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def storage_root_path(self) -> Path:
        return Path(self.LOCAL_STORAGE_ROOT).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
