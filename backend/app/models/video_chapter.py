import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VideoChapter(Base):
    __tablename__ = "video_chapters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chapter_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    chapter_type: Mapped[str] = mapped_column(
        String(40), default="concept", nullable=False
    )  # introduction | concept | demonstration | discussion | conclusion

    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    start_timestamp: Mapped[str] = mapped_column(String(20), nullable=False)
    end_timestamp: Mapped[str] = mapped_column(String(20), nullable=False)

    detailed_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    important_points: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    related_questions: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list, nullable=False)
    related_artifacts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    video: Mapped["Video"] = relationship("Video", back_populates="chapters")
