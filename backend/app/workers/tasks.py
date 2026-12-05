import json
import logging
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core import database as db_module
from app.core.config import get_settings
from app.core.exceptions import VideoMindError
from app.models.processing_job import ProcessingJob
from app.models.video import Video
from app.models.video_segment import VideoSegment
from app.services.audio.segmenter import segment_audio_window
from app.services.frames.segmenter import segment_frames_window
from app.services.jobs.manager import (
    mark_job_failed,
    rebuild_segments_if_needed,
    record_segment_completion,
    record_stage_checkpoint,
    register_generated_file,
)
from app.services.media_tools import probe_media_file
from app.services.storage.backend import get_storage_backend
from app.services.video.metadata import fetch_public_caption_cues, fetch_youtube_metadata
from app.services.video.timestamps import align_captions_to_segment, build_timestamp_manifest
from app.services.video.validation import validate_youtube_url
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def run_video_pipeline(job_id: str) -> dict[str, Any]:
    """
    Execute the complete segmented long-duration video pipeline with checkpointing,
    error recovery, and progress/ETA updates. Safe for 10+ hour videos.
    """
    db = db_module.SessionLocal()
    storage = get_storage_backend()
    try:
        job = db.get(ProcessingJob, job_id)
        if not job:
            return {"status": "missing", "job_id": job_id}
        video = db.get(Video, job.video_id)
        if not video:
            return {"status": "missing_video", "job_id": job_id}

        video.status = "processing"
        db.commit()

        # Stage 1: Video Validation
        record_stage_checkpoint(db, job, stage="validating_source", progress_percent=5.0)
        if video.source_type == "youtube":
            validated = validate_youtube_url(video.youtube_url or "")
            video.youtube_video_id = validated.video_id
            video.youtube_url = validated.canonical_url
            db.commit()
        elif not video.source_storage_key:
            mark_job_failed(
                db,
                job,
                video,
                error_code="MISSING_AUTHORIZED_MEDIA",
                error_message="No authorized video or audio file is attached to this record.",
                status="paused_requires_upload",
                video_status="awaiting_upload",
            )
            return {"status": "paused_requires_upload", "job_id": job.id}

        # Stage 2: Metadata Retrieval
        record_stage_checkpoint(db, job, stage="fetching_metadata", progress_percent=10.0)
        caption_cues: list[dict[str, Any]] = []
        if video.source_type == "youtube" and video.youtube_video_id:
            meta = fetch_youtube_metadata(video.youtube_video_id, video.youtube_url or "")
            video.title = meta.title
            video.channel_name = meta.channel_name
            video.channel_id = meta.channel_id
            video.thumbnail_url = meta.thumbnail_url
            if meta.duration_seconds > 0:
                video.duration_seconds = meta.duration_seconds
            video.original_language = meta.original_language
            video.available_captions = [c.to_dict() for c in meta.available_captions]
            if not video.source_storage_key:
                video.media_access_status = meta.media_access_status
                video.access_restriction_reason = meta.access_restriction_reason
            db.commit()

            # Save metadata JSON artifact
            meta_bytes = json.dumps(
                {
                    "video_id": meta.video_id,
                    "title": meta.title,
                    "channel_name": meta.channel_name,
                    "duration_seconds": meta.duration_seconds,
                    "original_language": meta.original_language,
                    "available_captions": [c.to_dict() for c in meta.available_captions],
                    "media_access_status": meta.media_access_status,
                },
                indent=2,
            ).encode("utf-8")
            meta_key = f"videos/{video.id}/jobs/{job.id}/metadata.json"
            stored_meta = storage.put_bytes(meta_key, meta_bytes, content_type="application/json")
            register_generated_file(
                db,
                video_id=video.id,
                job_id=job.id,
                file_type="metadata_json",
                file_name="metadata.json",
                mime_type="application/json",
                storage_key=stored_meta["storage_key"],
                size_bytes=stored_meta["size_bytes"],
                checksum_sha256=stored_meta["checksum_sha256"],
            )

            # Respect YouTube API policies: if user didn't upload an authorized file AND no public captions exist,
            # pause and request authorized upload rather than circumventing YouTube stream protections.
            if not video.source_storage_key:
                if meta.requires_authorized_upload or not meta.available_captions:
                    mark_job_failed(
                        db,
                        job,
                        video,
                        error_code="AUTHORIZED_UPLOAD_REQUIRED",
                        error_message=(
                            meta.access_restriction_reason
                            or "Direct YouTube media download is restricted. Upload an authorized video/audio file to extract audio and frames."
                        ),
                        status="paused_requires_upload",
                        video_status="awaiting_upload",
                    )
                    return {"status": "paused_requires_upload", "job_id": job.id}

                # Fetch public caption cues from first matching language or first available track
                selected_track = next(
                    (c for c in meta.available_captions if c.language_code == video.target_language and c.base_url),
                    None,
                ) or next((c for c in meta.available_captions if c.base_url), None)

                if selected_track and (selected_track.base_url or video.youtube_video_id):
                    try:
                        caption_cues = fetch_public_caption_cues(
                            selected_track.base_url or "",
                            video_id=video.youtube_video_id,
                            language_code=selected_track.language_code,
                        )
                    except TypeError:
                        caption_cues = fetch_public_caption_cues(selected_track.base_url or "")
                    cap_bytes = json.dumps(caption_cues, indent=2).encode("utf-8")
                    cap_key = f"videos/{video.id}/jobs/{job.id}/captions_{selected_track.language_code}.json"
                    stored_cap = storage.put_bytes(cap_key, cap_bytes, content_type="application/json")
                    register_generated_file(
                        db,
                        video_id=video.id,
                        job_id=job.id,
                        file_type="caption_track",
                        file_name=f"captions_{selected_track.language_code}.json",
                        mime_type="application/json",
                        storage_key=stored_cap["storage_key"],
                        size_bytes=stored_cap["size_bytes"],
                        checksum_sha256=stored_cap["checksum_sha256"],
                        metadata_json={"language_code": selected_track.language_code, "cue_count": len(caption_cues)},
                    )

        # Stage 3: Prepare authorized local media (if uploaded) & probe true duration
        record_stage_checkpoint(db, job, stage="preparing_media_segmentation", progress_percent=15.0)
        local_media_path: Path | None = None
        has_audio = False
        has_video = False

        with tempfile.TemporaryDirectory(prefix=f"videomind_{job.id}_") as tmp_dir_str:
            work_dir = Path(tmp_dir_str)
            if video.source_storage_key:
                local_media_path = storage.get_local_path(video.source_storage_key, destination_dir=work_dir)
                probe = probe_media_file(local_media_path)
                has_audio = probe.has_audio
                has_video = probe.has_video
                if probe.duration_seconds > 0:
                    video.duration_seconds = probe.duration_seconds
                    db.commit()

            segments = rebuild_segments_if_needed(db, job, video.duration_seconds)

            # Stage 4: Segment-by-Segment Processing with Checkpointing
            record_stage_checkpoint(db, job, stage="processing_segments", progress_percent=15.0)
            phase_start = time.monotonic()
            processed_this_run = 0

            for segment in segments:
                if segment.status == "completed":
                    continue  # Resume from checkpoint!

                segment.status = "processing"
                db.commit()

                try:
                    if local_media_path is not None:
                        if has_audio:
                            audio_meta = segment_audio_window(
                                video_id=video.id,
                                job_id=job.id,
                                segment_index=segment.segment_index,
                                source_media_path=local_media_path,
                                start_seconds=segment.start_time_seconds,
                                duration_seconds=max(1.0, segment.duration_seconds),
                                work_dir=work_dir,
                                storage=storage,
                            )
                            segment.audio_storage_key = audio_meta["storage_key"]
                            register_generated_file(
                                db,
                                video_id=video.id,
                                job_id=job.id,
                                file_type="audio_chunk",
                                file_name=audio_meta["file_name"],
                                mime_type=audio_meta["mime_type"],
                                storage_key=audio_meta["storage_key"],
                                size_bytes=audio_meta["size_bytes"],
                                checksum_sha256=audio_meta.get("checksum_sha256"),
                                metadata_json={
                                    "segment_index": segment.segment_index,
                                    "start_timestamp": segment.start_timestamp,
                                    "end_timestamp": segment.end_timestamp,
                                },
                            )

                        if has_video:
                            frames_meta = segment_frames_window(
                                video_id=video.id,
                                job_id=job.id,
                                segment_index=segment.segment_index,
                                source_media_path=local_media_path,
                                start_seconds=segment.start_time_seconds,
                                duration_seconds=max(1.0, segment.duration_seconds),
                                frame_interval_seconds=job.frame_interval_seconds,
                                work_dir=work_dir,
                                storage=storage,
                            )
                            segment.frame_storage_keys = [f["storage_key"] for f in frames_meta]
                            segment.frame_timestamps = [
                                {
                                    "timestamp_seconds": f["timestamp_seconds"],
                                    "timestamp_formatted": f["timestamp_formatted"],
                                    "storage_key": f["storage_key"],
                                }
                                for f in frames_meta
                            ]
                            for frame in frames_meta:
                                register_generated_file(
                                    db,
                                    video_id=video.id,
                                    job_id=job.id,
                                    file_type="extracted_frame",
                                    file_name=frame["file_name"],
                                    mime_type=frame["mime_type"],
                                    storage_key=frame["storage_key"],
                                    size_bytes=frame["size_bytes"],
                                    checksum_sha256=frame.get("checksum_sha256"),
                                    metadata_json={
                                        "segment_index": segment.segment_index,
                                        "timestamp_formatted": frame["timestamp_formatted"],
                                    },
                                )

                    if caption_cues:
                        segment.caption_excerpt = align_captions_to_segment(
                            caption_cues,
                            segment.start_time_seconds,
                            segment.end_time_seconds,
                        )

                    segment.checkpoint_metadata = {
                        "has_audio": bool(segment.audio_storage_key),
                        "frame_count": len(segment.frame_storage_keys or []),
                        "has_captions": bool(segment.caption_excerpt),
                    }
                    processed_this_run += 1
                    record_segment_completion(
                        db,
                        job=job,
                        segment=segment,
                        elapsed_seconds_since_segment_phase_start=(time.monotonic() - phase_start),
                        processed_this_run=processed_this_run,
                    )
                except Exception as seg_exc:
                    segment.status = "failed"
                    segment.retry_count += 1
                    segment.error_message = str(seg_exc)
                    job.failed_segments = (
                        db.query(VideoSegment)
                        .filter(VideoSegment.job_id == job.id, VideoSegment.status == "failed")
                        .count()
                    )
                    db.commit()
                    raise

        # Stage 5: Timestamp Manifest Finalization
        record_stage_checkpoint(db, job, stage="finalizing_manifest", progress_percent=97.0)
        all_segments = (
            db.query(VideoSegment)
            .filter(VideoSegment.job_id == job.id)
            .order_by(VideoSegment.segment_index.asc())
            .all()
        )
        manifest = build_timestamp_manifest(
            video_id=video.id,
            title=video.title,
            duration_seconds=video.duration_seconds,
            segments=[
                {
                    "segment_index": s.segment_index,
                    "start_seconds": s.start_time_seconds,
                    "end_seconds": s.end_time_seconds,
                    "start_timestamp": s.start_timestamp,
                    "end_timestamp": s.end_timestamp,
                    "audio_storage_key": s.audio_storage_key,
                    "frame_timestamps": s.frame_timestamps,
                    "caption_excerpt": s.caption_excerpt,
                }
                for s in all_segments
            ],
        )
        manifest_bytes = json.dumps(manifest, indent=2).encode("utf-8")
        manifest_key = f"videos/{video.id}/jobs/{job.id}/timestamp_manifest.json"
        stored_manifest = storage.put_bytes(manifest_key, manifest_bytes, content_type="application/json")
        register_generated_file(
            db,
            video_id=video.id,
            job_id=job.id,
            file_type="timestamp_manifest",
            file_name="timestamp_manifest.json",
            mime_type="application/json",
            storage_key=stored_manifest["storage_key"],
            size_bytes=stored_manifest["size_bytes"],
            checksum_sha256=stored_manifest["checksum_sha256"],
        )

        # Section 2: Automatically run AI Understanding BEFORE marking job 100% completed
        record_stage_checkpoint(db, job, stage="generating_ai_understanding", progress_percent=98.0)
        try:
            from app.services.ai.pipeline import run_ai_understanding_pipeline

            run_ai_understanding_pipeline(db, video)
        except Exception as ai_exc:
            logger.warning("Section 2 AI understanding deferred for video %s: %s", video.id, ai_exc)

        job.status = "completed"
        job.current_stage = "completed"
        job.progress_percent = 100.0
        job.estimated_remaining_seconds = 0.0
        job.completed_at = datetime.now(timezone.utc)
        video.status = "completed"
        db.commit()

        return {"status": "completed", "job_id": job.id, "total_segments": job.total_segments}

    except VideoMindError as exc:
        logger.warning("Pipeline domain error for job %s: %s", job_id, exc.message)
        job = db.get(ProcessingJob, job_id)
        video = db.get(Video, job.video_id) if job else None
        if job and video:
            mark_job_failed(db, job, video, error_code=exc.code, error_message=exc.message)
        return {"status": "failed", "job_id": job_id, "error": exc.message}
    except Exception as exc:
        logger.exception("Unexpected pipeline failure for job %s", job_id)
        job = db.get(ProcessingJob, job_id)
        video = db.get(Video, job.video_id) if job else None
        if job and video:
            mark_job_failed(db, job, video, error_code="PIPELINE_ERROR", error_message=str(exc))
        raise
    finally:
        db.close()


@celery_app.task(
    bind=True,
    name="videomind.process_video_job",
    autoretry_for=(OSError, ConnectionError),
    retry_backoff=True,
    retry_backoff_max=120,
    max_retries=3,
)
def process_video_job_task(self, job_id: str) -> dict[str, Any]:
    """Celery task entrypoint with automatic backoff retries on transient failures."""
    return run_video_pipeline(job_id)


def dispatch_processing_job(job: ProcessingJob, db) -> str:
    """
    Dispatch job to Celery + Redis queue. If CELERY_TASK_ALWAYS_EAGER is true, executes synchronously via Celery apply.
    If Redis is unreachable locally and CELERY_FALLBACK_BACKGROUND_THREAD is enabled, runs in a daemon thread
    so local development without Docker/Redis still processes jobs asynchronously.
    """
    settings = get_settings()
    if settings.CELERY_TASK_ALWAYS_EAGER:
        task_id = f"eager-{job.id[:8]}"
        job.celery_task_id = task_id
        db.commit()
        run_video_pipeline(job.id)
        return task_id

    if settings.CELERY_FALLBACK_BACKGROUND_THREAD and settings.CELERY_BROKER_URL.startswith("redis"):
        try:
            import redis

            redis.from_url(settings.CELERY_BROKER_URL, socket_connect_timeout=0.3).ping()
        except Exception as exc:
            logger.warning("Redis broker unreachable (%s); dispatching local background worker thread.", exc)
            thread_id = f"local-thread-{job.id[:8]}"
            job.queue_name = "local_background_worker"
            job.celery_task_id = thread_id
            db.commit()
            thread = threading.Thread(target=run_video_pipeline, args=(job.id,), daemon=True)
            thread.start()
            return thread_id

    try:
        async_result = process_video_job_task.apply_async(
            args=[job.id],
            queue="video_pipeline",
            retry=False,
        )
        job.celery_task_id = str(async_result.id)
        db.commit()
        return str(async_result.id)
    except Exception as exc:
        if not settings.CELERY_FALLBACK_BACKGROUND_THREAD:
            raise
        logger.warning("Redis/Celery broker unavailable (%s); dispatching local background worker thread.", exc)
        thread_id = f"local-thread-{job.id[:8]}"
        job.queue_name = "local_background_worker"
        job.celery_task_id = thread_id
        db.commit()
        thread = threading.Thread(target=run_video_pipeline, args=(job.id,), daemon=True)
        thread.start()
        return thread_id
