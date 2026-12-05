import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExtractedCodeBlock(Base):
    __tablename__ = "extracted_code_blocks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    block_index: Mapped[int] = mapped_column(Integer, nullable=False)

    programming_language: Mapped[str] = mapped_column(String(64), default="python", nullable=False)
    topic_name: Mapped[str] = mapped_column(String(300), nullable=False)
    source_method: Mapped[str] = mapped_column(
        String(64), default="transcript_and_captions", nullable=False
    )  # screen_ocr | ide_screenshot | slide | whiteboard | captions | spoken | uploaded_file

    start_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    video_timestamp: Mapped[str] = mapped_column(String(20), default="00:00:00", nullable=False)
    chapter_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Screenshot provenance for verification
    screenshot_storage_key: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    screenshot_file_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    is_ocr_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Three strictly separated code views
    original_code: Mapped[str] = mapped_column(Text, nullable=False)
    ai_reconstructed_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_corrected_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    code_diff: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_working_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Complete structured explanation (in source language + translations map)
    explanation_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    video: Mapped["Video"] = relationship("Video", back_populates="code_blocks")
