from pathlib import Path

from app.services.audio.extractor import extract_authorized_audio_segment
from app.services.storage.backend import StorageBackend


def segment_audio_window(
    video_id: str,
    job_id: str,
    segment_index: int,
    source_media_path: Path,
    start_seconds: float,
    duration_seconds: float,
    work_dir: Path,
    storage: StorageBackend,
) -> dict:
    """
    Extract and store one audio chunk for a segment window in secure object storage.
    Returns storage metadata (storage_key, size_bytes, checksum_sha256, file_name).
    """
    file_name = f"audio_chunk_{segment_index:05d}.wav"
    local_chunk_path = work_dir / file_name
    extract_authorized_audio_segment(
        source_media_path=source_media_path,
        output_audio_path=local_chunk_path,
        start_seconds=start_seconds,
        duration_seconds=duration_seconds,
    )
    storage_key = f"videos/{video_id}/jobs/{job_id}/audio/{file_name}"
    meta = storage.put_file(storage_key, local_chunk_path, content_type="audio/wav")
    local_chunk_path.unlink(missing_ok=True)
    return {
        **meta,
        "file_name": file_name,
        "mime_type": "audio/wav",
    }
