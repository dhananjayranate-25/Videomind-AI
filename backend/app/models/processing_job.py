import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    celery_task_id: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)
    queue_name: Mapped[str] = mapped_column(String(64), default="video_pipeline", nullable=False)

    # Status: queued | running | completed | failed | paused_requires_upload | retrying
    status: Mapped[str] = mapped_column(String(40), default="queued", index=True, nullable=False)
    current_stage: Mapped[str] = mapped_column(String(64), default="queued", nullable=False)
    progress_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    total_segments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_segments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_segments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Reliable ETA in seconds (None until measured throughput exists)
    estimated_remaining_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Retry & Checkpointing
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    last_checkpoint_stage: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_checkpoint_segment_index: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    checkpoint_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # Configuration snapshot for deterministic retries
    audio_chunk_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    frame_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)

    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    video: Mapped["Video"] = relationship("Video", back_populates="jobs")
    owner: Mapped["User"] = relationship("User", back_populates="jobs")
    segments: Mapped[list["VideoSegment"]] = relationship(
        "VideoSegment", back_populates="job", cascade="all, delete-orphan"
    )
