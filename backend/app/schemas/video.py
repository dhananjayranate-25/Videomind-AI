from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class CaptionTrackSchema(BaseModel):
    language_code: str
    language_name: str
    is_auto_generated: bool = False


class YouTubeAnalyzeRequest(BaseModel):
    youtube_url: str = Field(min_length=5, max_length=1024)
    target_language: str = Field(default="en", min_length=2, max_length=20)
    project_id: Optional[str] = None
    audio_chunk_seconds: int = Field(default=300, ge=30, le=1800)
    frame_interval_seconds: int = Field(default=60, ge=5, le=600)
    authorization_confirmed: bool = Field(
        default=True,
        description="User confirms lawful authorization for YouTube caption/metadata analysis.",
    )


class YouTubeValidateRequest(BaseModel):
    youtube_url: str = Field(min_length=5, max_length=1024)


class YouTubeValidationResponse(BaseModel):
    valid: bool
    video_id: Optional[str] = None
    canonical_url: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    title: Optional[str] = None
    channel_name: Optional[str] = None
    channel_id: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_seconds: float = 0.0
    duration_formatted: str = "00:00:00"
    original_language: Optional[str] = None
    available_captions: list[CaptionTrackSchema] = Field(default_factory=list)
    media_access_status: str = "pending"
    access_restriction_reason: Optional[str] = None
    requires_authorized_upload: bool = False


class GeneratedFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    job_id: Optional[str]
    file_type: str
    file_name: str
    mime_type: str
    size_bytes: int
    checksum_sha256: Optional[str]
    metadata_json: dict[str, Any]
    download_url: Optional[str] = None
    created_at: datetime


class VideoSegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    segment_index: int
    segment_type: str
    start_time_seconds: float
    end_time_seconds: float
    duration_seconds: float
    start_timestamp: str
    end_timestamp: str
    status: str
    retry_count: int
    audio_storage_key: Optional[str]
    frame_storage_keys: list[str]
    frame_timestamps: list[dict[str, Any]]
    caption_excerpt: Optional[str]
    error_message: Optional[str]
    processed_at: Optional[datetime]


class ProcessingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    celery_task_id: Optional[str]
    queue_name: str
    status: str
    current_stage: str
    progress_percent: float
    total_segments: int
    completed_segments: int
    failed_segments: int
    estimated_remaining_seconds: Optional[float]
    retry_count: int
    max_retries: int
    last_checkpoint_stage: Optional[str]
    last_checkpoint_segment_index: int
    audio_chunk_seconds: int
    frame_interval_seconds: int
    error_code: Optional[str]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class VideoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    project_id: Optional[str]
    source_type: str
    youtube_url: Optional[str]
    youtube_video_id: Optional[str]
    title: str
    channel_name: Optional[str]
    channel_id: Optional[str]
    thumbnail_url: Optional[str]
    duration_seconds: float
    duration_formatted: str = "00:00:00"
    original_language: Optional[str]
    target_language: str
    available_captions: list[dict[str, Any]]
    authorization_confirmed: bool
    media_access_status: str
    access_restriction_reason: Optional[str]
    status: str
    latest_job: Optional[ProcessingJobResponse] = None
    created_at: datetime
    updated_at: datetime


class VideoDetailResponse(VideoResponse):
    segments: list[VideoSegmentResponse] = Field(default_factory=list)
    generated_files: list[GeneratedFileResponse] = Field(default_factory=list)
