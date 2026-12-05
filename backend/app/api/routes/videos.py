from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError, ValidationError, VideoMindError
from app.models.generated_file import GeneratedFile
from app.models.processing_job import ProcessingJob
from app.models.project import Project
from app.models.user import User
from app.models.video import Video
from app.models.video_segment import VideoSegment
from app.schemas.video import (
    CaptionTrackSchema,
    GeneratedFileResponse,
    ProcessingJobResponse,
    VideoDetailResponse,
    VideoResponse,
    VideoSegmentResponse,
    YouTubeAnalyzeRequest,
    YouTubeValidateRequest,
    YouTubeValidationResponse,
)
from app.services.jobs.manager import create_processing_job, prepare_job_for_retry
from app.services.media_tools import probe_media_file
from app.services.storage.backend import get_storage_backend
from app.services.video.metadata import fetch_youtube_metadata
from app.services.video.timestamps import format_timestamp
from app.services.video.validation import validate_uploaded_media_file, validate_youtube_url
from app.workers.tasks import dispatch_processing_job

router = APIRouter(prefix="/videos", tags=["Videos"])


def _serialize_video(db: Session, video: Video) -> VideoResponse:
    latest_job = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.video_id == video.id)
        .order_by(ProcessingJob.created_at.desc())
        .first()
    )
    return VideoResponse(
        id=video.id,
        owner_id=video.owner_id,
        project_id=video.project_id,
        source_type=video.source_type,
        youtube_url=video.youtube_url,
        youtube_video_id=video.youtube_video_id,
        title=video.title,
        channel_name=video.channel_name,
        channel_id=video.channel_id,
        thumbnail_url=video.thumbnail_url,
        duration_seconds=video.duration_seconds,
        duration_formatted=format_timestamp(video.duration_seconds),
        original_language=video.original_language,
        target_language=video.target_language,
        available_captions=video.available_captions or [],
        authorization_confirmed=video.authorization_confirmed,
        media_access_status=video.media_access_status,
        access_restriction_reason=video.access_restriction_reason,
        status=video.status,
        latest_job=ProcessingJobResponse.model_validate(latest_job) if latest_job else None,
        created_at=video.created_at,
        updated_at=video.updated_at,
    )


def _validate_project_ownership(db: Session, project_id: Optional[str], owner_id: str) -> Optional[str]:
    if not project_id:
        return None
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == owner_id).first()
    if not project:
        raise ResourceNotFoundError("Selected project was not found.", code="PROJECT_NOT_FOUND")
    return project.id


@router.post("/validate-youtube", response_model=YouTubeValidationResponse)
def validate_youtube_endpoint(
    payload: YouTubeValidateRequest,
    _current_user: User = Depends(get_current_user),
) -> YouTubeValidationResponse:
    """Validate a YouTube URL and fetch metadata + policy/caption availability."""
    try:
        validated = validate_youtube_url(payload.youtube_url)
        meta = fetch_youtube_metadata(validated.video_id, validated.canonical_url)
        return YouTubeValidationResponse(
            valid=True,
            video_id=meta.video_id,
            canonical_url=meta.canonical_url,
            title=meta.title,
            channel_name=meta.channel_name,
            channel_id=meta.channel_id,
            thumbnail_url=meta.thumbnail_url,
            duration_seconds=meta.duration_seconds,
            duration_formatted=format_timestamp(meta.duration_seconds),
            original_language=meta.original_language,
            available_captions=[
                CaptionTrackSchema(
                    language_code=c.language_code,
                    language_name=c.language_name,
                    is_auto_generated=c.is_auto_generated,
                )
                for c in meta.available_captions
            ],
            media_access_status=meta.media_access_status,
            access_restriction_reason=meta.access_restriction_reason,
            requires_authorized_upload=meta.requires_authorized_upload,
        )
    except VideoMindError as exc:
        return YouTubeValidationResponse(
            valid=False,
            error_code=exc.code,
            error_message=exc.message,
        )


@router.post("/analyze-youtube", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
def analyze_youtube_video(
    payload: YouTubeAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoResponse:
    """Create a Video + segmented ProcessingJob from a validated YouTube URL and dispatch background processing."""
    project_id = _validate_project_ownership(db, payload.project_id, current_user.id)
    validated = validate_youtube_url(payload.youtube_url)
    meta = fetch_youtube_metadata(validated.video_id, validated.canonical_url)

    video = Video(
        owner_id=current_user.id,
        project_id=project_id,
        source_type="youtube",
        youtube_url=meta.canonical_url,
        youtube_video_id=meta.video_id,
        title=meta.title,
        channel_name=meta.channel_name,
        channel_id=meta.channel_id,
        thumbnail_url=meta.thumbnail_url,
        duration_seconds=meta.duration_seconds,
        original_language=meta.original_language,
        target_language=payload.target_language,
        available_captions=[c.to_dict() for c in meta.available_captions],
        authorization_confirmed=payload.authorization_confirmed,
        media_access_status=meta.media_access_status,
        access_restriction_reason=meta.access_restriction_reason,
        status="queued",
    )
    db.add(video)
    db.commit()
    db.refresh(video)

    job = create_processing_job(
        db=db,
        video=video,
        owner_id=current_user.id,
        audio_chunk_seconds=payload.audio_chunk_seconds,
        frame_interval_seconds=payload.frame_interval_seconds,
    )
    dispatch_processing_job(job, db)
    db.refresh(video)
    return _serialize_video(db, video)


@router.post("/upload", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
def upload_authorized_video(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    target_language: str = Form(default="en"),
    project_id: Optional[str] = Form(default=None),
    authorization_confirmed: bool = Form(default=False),
    audio_chunk_seconds: int = Form(default=300),
    frame_interval_seconds: int = Form(default=60),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoResponse:
    """Upload an authorized video or audio file, probe metadata, segment, and process in background."""
    settings = get_settings()
    resolved_project_id = _validate_project_ownership(db, project_id, current_user.id)
    safe_name = validate_uploaded_media_file(
        filename=file.filename or "",
        content_type=file.content_type,
        size_bytes=file.size,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        authorization_confirmed=authorization_confirmed,
    )

    video = Video(
        owner_id=current_user.id,
        project_id=resolved_project_id,
        source_type="upload",
        title=(title or Path(safe_name).stem).strip()[:500],
        channel_name="Authorized Upload",
        duration_seconds=0.0,
        original_language=target_language,
        target_language=target_language,
        available_captions=[],
        authorization_confirmed=True,
        media_access_status="authorized_upload",
        status="queued",
    )
    db.add(video)
    db.commit()
    db.refresh(video)

    storage = get_storage_backend()
    storage_key = f"videos/{video.id}/source/{safe_name}"
    stored = storage.put_stream(
        key=storage_key,
        stream=file.file,
        content_type=file.content_type or "application/octet-stream",
        max_bytes=settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024,
    )

    try:
        local_path = storage.get_local_path(storage_key)
        probe = probe_media_file(local_path)
    except Exception:
        storage.delete(storage_key)
        db.delete(video)
        db.commit()
        raise

    video.source_storage_key = stored["storage_key"]
    video.source_mime_type = file.content_type or "application/octet-stream"
    video.source_size_bytes = stored["size_bytes"]
    video.duration_seconds = probe.duration_seconds
    video.metadata_extra = {
        "has_audio": probe.has_audio,
        "has_video": probe.has_video,
        "format_name": probe.format_name,
    }
    db.commit()
    db.refresh(video)

    job = create_processing_job(
        db=db,
        video=video,
        owner_id=current_user.id,
        audio_chunk_seconds=max(30, min(1800, audio_chunk_seconds)),
        frame_interval_seconds=max(5, min(600, frame_interval_seconds)),
    )
    dispatch_processing_job(job, db)
    db.refresh(video)
    return _serialize_video(db, video)


@router.post("/{video_id}/upload-media", response_model=VideoResponse)
def attach_authorized_media_to_video(
    video_id: str,
    file: UploadFile = File(...),
    authorization_confirmed: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoResponse:
    """
    Attach an authorized video/audio upload to an existing YouTube Video record
    (e.g., when YouTube media extraction was restricted) and resume/start segmentation.
    """
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == current_user.id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")

    settings = get_settings()
    safe_name = validate_uploaded_media_file(
        filename=file.filename or "",
        content_type=file.content_type,
        size_bytes=file.size,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        authorization_confirmed=authorization_confirmed,
    )

    storage = get_storage_backend()
    storage_key = f"videos/{video.id}/source/{safe_name}"
    stored = storage.put_stream(
        key=storage_key,
        stream=file.file,
        content_type=file.content_type or "application/octet-stream",
        max_bytes=settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024,
    )
    local_path = storage.get_local_path(storage_key)
    probe = probe_media_file(local_path)

    video.source_storage_key = stored["storage_key"]
    video.source_mime_type = file.content_type or "application/octet-stream"
    video.source_size_bytes = stored["size_bytes"]
    video.authorization_confirmed = True
    video.media_access_status = "authorized_upload"
    video.access_restriction_reason = None
    if probe.duration_seconds > 0:
        video.duration_seconds = probe.duration_seconds
    db.commit()

    latest_job = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.video_id == video.id)
        .order_by(ProcessingJob.created_at.desc())
        .first()
    )
    if latest_job and latest_job.status in {"paused_requires_upload", "failed"}:
        job = prepare_job_for_retry(db, latest_job.id, current_user.id)
    else:
        job = create_processing_job(
            db=db,
            video=video,
            owner_id=current_user.id,
            audio_chunk_seconds=settings.DEFAULT_AUDIO_CHUNK_SECONDS,
            frame_interval_seconds=settings.DEFAULT_FRAME_INTERVAL_SECONDS,
        )
    dispatch_processing_job(job, db)
    db.refresh(video)
    return _serialize_video(db, video)


@router.get("", response_model=list[VideoResponse])
def list_videos(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    project_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VideoResponse]:
    query = db.query(Video).filter(Video.owner_id == current_user.id)
    if status_filter:
        query = query.filter(Video.status == status_filter)
    if project_id:
        query = query.filter(Video.project_id == project_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter((Video.title.ilike(pattern)) | (Video.channel_name.ilike(pattern)))
    videos = query.order_by(Video.created_at.desc()).offset(offset).limit(limit).all()
    return [_serialize_video(db, v) for v in videos]


@router.get("/{video_id}", response_model=VideoDetailResponse)
def get_video_detail(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoDetailResponse:
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == current_user.id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")

    base = _serialize_video(db, video)
    segments = (
        db.query(VideoSegment)
        .filter(VideoSegment.video_id == video.id)
        .order_by(VideoSegment.segment_index.asc())
        .all()
    )
    if base.latest_job:
        segments = [s for s in segments if s.job_id == base.latest_job.id]

    files = (
        db.query(GeneratedFile)
        .filter(GeneratedFile.video_id == video.id)
        .order_by(GeneratedFile.created_at.desc())
        .all()
    )
    file_responses = [
        GeneratedFileResponse(
            id=f.id,
            video_id=f.video_id,
            job_id=f.job_id,
            file_type=f.file_type,
            file_name=f.file_name,
            mime_type=f.mime_type,
            size_bytes=f.size_bytes,
            checksum_sha256=f.checksum_sha256,
            metadata_json=f.metadata_json,
            download_url=f"/api/v1/files/{f.id}/download",
            created_at=f.created_at,
        )
        for f in files
    ]

    return VideoDetailResponse(
        **base.model_dump(),
        segments=[VideoSegmentResponse.model_validate(s) for s in segments],
        generated_files=file_responses,
    )


@router.get("/{video_id}/stream-source")
def stream_authorized_video_source(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream an authorized uploaded media file for in-browser playback and timestamp seeking."""
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == current_user.id).first()
    if not video or not video.source_storage_key:
        raise ResourceNotFoundError("Authorized media source not found.", code="MEDIA_SOURCE_NOT_FOUND")
    storage = get_storage_backend()
    try:
        local_path = storage.get_local_path(video.source_storage_key)
        return FileResponse(
            path=str(local_path),
            media_type=video.source_mime_type or "video/mp4",
        )
    except Exception:
        data = storage.read_bytes(video.source_storage_key)
        return Response(content=data, media_type=video.source_mime_type or "video/mp4")


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == current_user.id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")
    if video.source_storage_key:
        try:
            get_storage_backend().delete(video.source_storage_key)
        except Exception:
            pass
    db.delete(video)
    db.commit()
