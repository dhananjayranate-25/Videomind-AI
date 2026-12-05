from pathlib import Path

from app.services.frames.extractor import extract_authorized_frames_for_window
from app.services.storage.backend import StorageBackend


def segment_frames_window(
    video_id: str,
    job_id: str,
    segment_index: int,
    source_media_path: Path,
    start_seconds: float,
    duration_seconds: float,
    frame_interval_seconds: int,
    work_dir: Path,
    storage: StorageBackend,
) -> list[dict]:
    """
    Extract and upload frames belonging to one time segment window to object storage.
    """
    frames = extract_authorized_frames_for_window(
        source_media_path=source_media_path,
        output_dir=work_dir / f"frames_{segment_index:05d}",
        start_seconds=start_seconds,
        duration_seconds=duration_seconds,
        frame_interval_seconds=frame_interval_seconds,
        segment_index=segment_index,
    )
    stored_frames: list[dict] = []
    for frame in frames:
        local_path: Path = frame["local_path"]
        file_name: str = frame["file_name"]
        storage_key = f"videos/{video_id}/jobs/{job_id}/frames/{file_name}"
        meta = storage.put_file(storage_key, local_path, content_type="image/jpeg")
        local_path.unlink(missing_ok=True)
        stored_frames.append(
            {
                **meta,
                "file_name": file_name,
                "mime_type": "image/jpeg",
                "timestamp_seconds": frame["timestamp_seconds"],
                "timestamp_formatted": frame["timestamp_formatted"],
            }
        )
    return stored_frames
