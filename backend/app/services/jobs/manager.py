from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundError, ValidationError
from app.models.generated_file import GeneratedFile
from app.models.processing_job import ProcessingJob
from app.models.video import Video
from app.models.video_segment import VideoSegment
from app.services.video.timestamps import build_segment_windows


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_processing_job(
    db: Session,
    video: Video,
    owner_id: str,
    audio_chunk_seconds: int,
    frame_interval_seconds: int,
    queue_name: str = "video_pipeline",
) -> ProcessingJob:
    """Create a new ProcessingJob and initialize deterministic VideoSegment checkpoints."""
    settings = get_settings()
    windows = build_segment_windows(video.duration_seconds, chunk_seconds=audio_chunk_seconds)

    job = ProcessingJob(
        video_id=video.id,
        owner_id=owner_id,
        queue_name=queue_name,
        status="queued",
        current_stage="queued",
        progress_percent=0.0,
        total_segments=len(windows),
        completed_segments=0,
        failed_segments=0,
        estimated_remaining_seconds=None,
        retry_count=0,
        max_retries=settings.MAX_JOB_RETRIES,
        last_checkpoint_stage=None,
        last_checkpoint_segment_index=-1,
        checkpoint_data={"completed_stages": [], "segment_count": len(windows)},
        audio_chunk_seconds=audio_chunk_seconds,
        frame_interval_seconds=frame_interval_seconds,
    )
    db.add(job)
    db.flush()

    for win in windows:
        segment = VideoSegment(
            video_id=video.id,
            job_id=job.id,
            segment_index=win.index,
            segment_type="audio_and_frame" if video.source_type == "upload" or video.source_storage_key else "caption_and_timestamp",
            start_time_seconds=win.start_seconds,
            end_time_seconds=win.end_seconds,
            duration_seconds=win.duration_seconds,
            start_timestamp=win.start_timestamp,
            end_timestamp=win.end_timestamp,
            status="pending",
        )
        db.add(segment)

    video.status = "queued"
    db.commit()
    db.refresh(job)
    return job


def rebuild_segments_if_needed(db: Session, job: ProcessingJob, duration_seconds: float) -> list[VideoSegment]:
    """
    If initial duration was 0 (e.g. probed later from uploaded media), rebuild segment windows
    while preserving any already-completed segments if counts match.
    """
    existing = (
        db.query(VideoSegment)
        .filter(VideoSegment.job_id == job.id)
        .order_by(VideoSegment.segment_index.asc())
        .all()
    )
    windows = build_segment_windows(duration_seconds, chunk_seconds=job.audio_chunk_seconds)
    if existing and len(existing) == len(windows) and existing[0].end_time_seconds == windows[0].end_seconds:
        return existing

    # Only replace if no segments have completed yet
    if any(seg.status == "completed" for seg in existing):
        return existing

    for seg in existing:
        db.delete(seg)
    db.flush()

    video = db.get(Video, job.video_id)
    has_media = bool(video and video.source_storage_key)
    new_segments: list[VideoSegment] = []
    for win in windows:
        seg = VideoSegment(
            video_id=job.video_id,
            job_id=job.id,
            segment_index=win.index,
            segment_type="audio_and_frame" if has_media else "caption_and_timestamp",
            start_time_seconds=win.start_seconds,
            end_time_seconds=win.end_seconds,
            duration_seconds=win.duration_seconds,
            start_timestamp=win.start_timestamp,
            end_timestamp=win.end_timestamp,
            status="pending",
        )
        db.add(seg)
        new_segments.append(seg)

    job.total_segments = len(new_segments)
    db.commit()
    for seg in new_segments:
        db.refresh(seg)
    return new_segments


def record_stage_checkpoint(
    db: Session,
    job: ProcessingJob,
    stage: str,
    progress_percent: float,
    status: str = "running",
    extra_checkpoint: Optional[dict[str, Any]] = None,
) -> None:
    """Persist stage progress and checkpoint state."""
    job.status = status
    job.current_stage = stage
    job.progress_percent = round(min(100.0, max(0.0, progress_percent)), 2)
    job.last_checkpoint_stage = stage
    data = dict(job.checkpoint_data or {})
    stages = list(data.get("completed_stages") or [])
    if stage not in stages:
        stages.append(stage)
    data["completed_stages"] = stages
    if extra_checkpoint:
        data.update(extra_checkpoint)
    job.checkpoint_data = data
    if job.started_at is None and status == "running":
        job.started_at = _utcnow()
    db.commit()


def record_segment_completion(
    db: Session,
    job: ProcessingJob,
    segment: VideoSegment,
    elapsed_seconds_since_segment_phase_start: float,
    processed_this_run: int,
) -> None:
    """Mark one segment completed and recalculate reliable progress & ETA."""
    segment.status = "completed"
    segment.error_message = None
    segment.processed_at = _utcnow()
    db.flush()

    completed_count = (
        db.query(VideoSegment)
        .filter(VideoSegment.job_id == job.id, VideoSegment.status == "completed")
        .count()
    )
    total = max(1, job.total_segments)
    job.completed_segments = completed_count
    job.last_checkpoint_segment_index = max(job.last_checkpoint_segment_index, segment.segment_index)

    # Progress allocates 15% to setup stages, 80% to segment processing, 5% to finalization
    segment_ratio = completed_count / total
    job.progress_percent = round(15.0 + segment_ratio * 80.0, 2)

    remaining = max(0, total - completed_count)
    if processed_this_run >= 1 and elapsed_seconds_since_segment_phase_start > 0:
        avg_per_segment = elapsed_seconds_since_segment_phase_start / processed_this_run
        job.estimated_remaining_seconds = round(avg_per_segment * remaining, 1)
    else:
        job.estimated_remaining_seconds = None

    db.commit()


def mark_job_failed(
    db: Session,
    job: ProcessingJob,
    video: Video,
    error_code: str,
    error_message: str,
    status: str = "failed",
    video_status: str = "failed",
) -> None:
    """Persist structured job failure while preserving completed segment checkpoints."""
    job.status = status
    job.error_code = error_code
    job.error_message = error_message
    job.estimated_remaining_seconds = None
    video.status = video_status
    db.commit()


def prepare_job_for_retry(db: Session, job_id: str, owner_id: str) -> ProcessingJob:
    """Reset failed/paused job state for checkpointed retry without wiping completed segments."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id, ProcessingJob.owner_id == owner_id).first()
    if not job:
        raise ResourceNotFoundError("Processing job not found.", code="JOB_NOT_FOUND")
    if job.status == "running":
        raise ValidationError("Job is currently running.", code="JOB_ALREADY_RUNNING")
    if job.retry_count >= job.max_retries and job.status == "failed":
        # Allow explicit manual user retry while incrementing retry_count and extending max_retries by 1
        job.max_retries += 1

    # Reset only failed/processing segments back to pending; keep completed segments intact!
    (
        db.query(VideoSegment)
        .filter(VideoSegment.job_id == job.id, VideoSegment.status.in_(["failed", "processing"]))
        .update({"status": "pending", "error_message": None}, synchronize_session=False)
    )

    job.status = "queued"
    job.current_stage = "retrying_from_checkpoint"
    job.error_code = None
    job.error_message = None
    job.failed_segments = 0
    job.retry_count += 1
    video = db.get(Video, job.video_id)
    if video:
        video.status = "queued"
    db.commit()
    db.refresh(job)
    return job


def register_generated_file(
    db: Session,
    video_id: str,
    job_id: Optional[str],
    file_type: str,
    file_name: str,
    mime_type: str,
    storage_key: str,
    size_bytes: int,
    checksum_sha256: Optional[str] = None,
    metadata_json: Optional[dict[str, Any]] = None,
) -> GeneratedFile:
    record = GeneratedFile(
        video_id=video_id,
        job_id=job_id,
        file_type=file_type,
        file_name=file_name,
        mime_type=mime_type,
        storage_key=storage_key,
        size_bytes=size_bytes,
        checksum_sha256=checksum_sha256,
        metadata_json=metadata_json or {},
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
