import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExtractedVisual(Base):
    __tablename__ = "extracted_visuals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    figure_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)

    # Category: neural_network | diagram | flowchart | chart_graph | table | ppt_slide | whiteboard | ide_code | software_ui | photo | visual_scene
    visual_category: Mapped[str] = mapped_column(String(64), default="visual_scene", nullable=False)
    timestamp_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    timestamp_formatted: Mapped[str] = mapped_column(String(20), default="00:00:00", nullable=False)
    chapter_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    topic_name: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)

    # Original preserved image frame
    image_storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    image_file_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    perceptual_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Structured visual understanding + translations
    explanation_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    video: Mapped["Video"] = relationship("Video", back_populates="extracted_visuals")
