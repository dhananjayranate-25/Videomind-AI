import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Video(Base):
    __tablename__ = "videos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )

    # Source provenance: "youtube" | "upload"
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    youtube_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    youtube_video_id: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)

    # Metadata
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    channel_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    channel_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    original_language: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    target_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    available_captions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    metadata_extra: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # Policy, permissions & authorized media state
    authorization_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    media_access_status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False
    )  # pending | captions_available | authorized_upload | restricted_upload_required | unavailable
    access_restriction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Stored source file key (for authorized uploads)
    source_storage_key: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    source_mime_type: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Lifecycle status
    status: Mapped[str] = mapped_column(
        String(40), default="queued", index=True, nullable=False
    )  # queued | processing | completed | failed | awaiting_upload

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner: Mapped["User"] = relationship("User", back_populates="videos")
    project: Mapped[Optional["Project"]] = relationship("Project", back_populates="videos")
    jobs: Mapped[list["ProcessingJob"]] = relationship(
        "ProcessingJob", back_populates="video", cascade="all, delete-orphan"
    )
    segments: Mapped[list["VideoSegment"]] = relationship(
        "VideoSegment", back_populates="video", cascade="all, delete-orphan"
    )
    generated_files: Mapped[list["GeneratedFile"]] = relationship(
        "GeneratedFile", back_populates="video", cascade="all, delete-orphan"
    )
    transcript_segments: Mapped[list["TranscriptSegment"]] = relationship(
        "TranscriptSegment", back_populates="video", cascade="all, delete-orphan"
    )
    chapters: Mapped[list["VideoChapter"]] = relationship(
        "VideoChapter", back_populates="video", cascade="all, delete-orphan"
    )
    analysis: Mapped[Optional["VideoAnalysis"]] = relationship(
        "VideoAnalysis", back_populates="video", uselist=False, cascade="all, delete-orphan"
    )
    code_blocks: Mapped[list["ExtractedCodeBlock"]] = relationship(
        "ExtractedCodeBlock", back_populates="video", cascade="all, delete-orphan"
    )
    extracted_visuals: Mapped[list["ExtractedVisual"]] = relationship(
        "ExtractedVisual", back_populates="video", cascade="all, delete-orphan"
    )
    knowledge_chunks: Mapped[list["VideoKnowledgeChunk"]] = relationship(
        "VideoKnowledgeChunk", back_populates="video", cascade="all, delete-orphan"
    )
    chat_sessions: Mapped[list["ChatSession"]] = relationship(
        "ChatSession", back_populates="video", cascade="all, delete-orphan"
    )
    saved_notes: Mapped[list["SavedNote"]] = relationship(
        "SavedNote", back_populates="video", cascade="all, delete-orphan"
    )
