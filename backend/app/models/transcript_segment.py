import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False)
    utterance_index: Mapped[int] = mapped_column(Integer, nullable=False)

    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    start_timestamp: Mapped[str] = mapped_column(String(20), nullable=False)
    end_timestamp: Mapped[str] = mapped_column(String(20), nullable=False)

    speaker_label: Mapped[str] = mapped_column(String(64), default="Instructor", nullable=False)
    original_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    translated_texts: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)

    is_unclear: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.95, nullable=False)
    technical_terms: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    video: Mapped["Video"] = relationship("Video", back_populates="transcript_segments")
