import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VideoAnalysis(Base):
    __tablename__ = "video_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )

    detected_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    language_settings: Mapped[dict[str, str]] = mapped_column(
        JSON,
        default=lambda: {
            "summary": "en",
            "transcript": "en",
            "chapter_notes": "en",
            "code_explanation": "en",
            "image_explanation": "en",
            "chat_answers": "en",
        },
        nullable=False,
    )

    # Completeness & coverage validation (mandatory before marking analysis complete)
    completeness_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending | complete | incomplete_missing_segments
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    total_expected_segments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    covered_segments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    coverage_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    coverage_report: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # Structured knowledge outputs keyed by language code (e.g. {"en": {...}, "mr": {...}})
    summaries_by_lang: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    teaching_by_lang: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    preserved_technical_terms: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    video: Mapped["Video"] = relationship("Video", back_populates="analysis")
