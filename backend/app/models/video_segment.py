import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VideoSegment(Base):
    __tablename__ = "video_segments"
    __table_args__ = (
        UniqueConstraint("job_id", "segment_index", name="uq_job_segment_index"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )

    segment_index: Mapped[int] = mapped_column(Integer, nullable=False)
    segment_type: Mapped[str] = mapped_column(String(32), default="audio_and_frame", nullable=False)

    start_time_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_time_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    start_timestamp: Mapped[str] = mapped_column(String(20), nullable=False)
    end_timestamp: Mapped[str] = mapped_column(String(20), nullable=False)

    # Status: pending | processing | completed | failed
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    audio_storage_key: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    frame_storage_keys: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    frame_timestamps: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    caption_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checkpoint_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    video: Mapped["Video"] = relationship("Video", back_populates="segments")
    job: Mapped["ProcessingJob"] = relationship("ProcessingJob", back_populates="segments")
