import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import database as db_module
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.main import app
from app.models import Base, ProcessingJob, VideoSegment
from app.services.media_tools import get_ffmpeg_executable
from app.services.video.metadata import CaptionTrackInfo, YouTubeMetadataResult
from app.services.video.timestamps import build_segment_windows, format_timestamp
from app.services.video.validation import validate_youtube_url


@pytest.fixture()
def client_and_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_videomind.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("LOCAL_STORAGE_ROOT", str(storage_dir))
    monkeypatch.setenv("CELERY_TASK_ALWAYS_EAGER", "true")
    monkeypatch.setenv("CELERY_FALLBACK_BACKGROUND_THREAD", "false")
    get_settings.cache_clear()

    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "SessionLocal", TestSessionLocal)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_module.get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestSessionLocal, tmp_path

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _create_synthetic_mp4(path: Path, duration_seconds: int = 8) -> Path:
    ffmpeg = get_ffmpeg_executable()
    cmd = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc=size=320x240:rate=10:duration={duration_seconds}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:sample_rate=16000:duration={duration_seconds}",
        "-c:v",
        "mpeg4",
        "-c:a",
        "aac",
        "-shortest",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"FFmpeg failed creating test video: {proc.stderr}"
    return path


def _register_and_auth_headers(client: TestClient) -> tuple[dict[str, str], str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "creator@videomind.ai",
            "full_name": "Alex Rivera",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    projects = client.get("/api/v1/projects", headers={"Authorization": f"Bearer {token}"}).json()
    return {"Authorization": f"Bearer {token}"}, projects[0]["id"]


def test_youtube_url_validation_and_long_duration_segmentation():
    valid_urls = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ?t=42",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
        "https://www.youtube.com/live/dQw4w9WgXcQ",
    ]
    for url in valid_urls:
        res = validate_youtube_url(url)
        assert res.video_id == "dQw4w9WgXcQ"
        assert res.canonical_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    for bad_url in ["", "https://vimeo.com/12345", "https://youtube.com/watch?v=short"]:
        with pytest.raises(ValidationError):
            validate_youtube_url(bad_url)

    # Verify 10-hour (36,000s) video segmentation into 300s chunks
    windows = build_segment_windows(36000, chunk_seconds=300)
    assert len(windows) == 120
    assert windows[0].start_timestamp == "00:00:00"
    assert windows[-1].end_timestamp == "10:00:00"
    assert format_timestamp(36615) == "10:10:15"


def test_authorized_upload_full_pipeline_and_checkpoint_retry(client_and_db):
    client, SessionLocal, tmp_path = client_and_db
    headers, project_id = _register_and_auth_headers(client)

    sample_video = _create_synthetic_mp4(tmp_path / "sample_long_test.mp4", duration_seconds=65)

    # Reject upload if authorization is not confirmed
    with open(sample_video, "rb") as fh:
        denied = client.post(
            "/api/v1/videos/upload",
            headers=headers,
            data={"authorization_confirmed": "false", "target_language": "en"},
            files={"file": ("sample_long_test.mp4", fh, "video/mp4")},
        )
    assert denied.status_code == 422

    # Authorized upload runs real FFmpeg chunked audio + frame extraction
    with open(sample_video, "rb") as fh:
        uploaded = client.post(
            "/api/v1/videos/upload",
            headers=headers,
            data={
                "title": "Synthetic 65s Engineering Lecture",
                "target_language": "en",
                "project_id": project_id,
                "authorization_confirmed": "true",
                "audio_chunk_seconds": "30",
                "frame_interval_seconds": "20",
            },
            files={"file": ("sample_long_test.mp4", fh, "video/mp4")},
        )
    assert uploaded.status_code == 201, uploaded.text
    video_data = uploaded.json()
    video_id = video_data["id"]
    job_id = video_data["latest_job"]["id"]

    detail = client.get(f"/api/v1/videos/{video_id}", headers=headers).json()
    assert detail["status"] == "completed"
    assert detail["latest_job"]["progress_percent"] == 100.0
    # 65 seconds / 30s chunks = 3 segments
    assert detail["latest_job"]["total_segments"] == 3
    assert detail["latest_job"]["completed_segments"] == 3
    assert len(detail["segments"]) == 3
    assert all(seg["audio_storage_key"] for seg in detail["segments"])
    assert all(len(seg["frame_storage_keys"]) >= 1 for seg in detail["segments"])

    # Download timestamp manifest generated file
    manifest_file = next(f for f in detail["generated_files"] if f["file_type"] == "timestamp_manifest")
    dl = client.get(manifest_file["download_url"], headers=headers)
    assert dl.status_code == 200
    manifest_json = json.loads(dl.content.decode("utf-8"))
    assert manifest_json["total_segments"] == 3

    # Test checkpointed retry: mark segment 2 failed and job failed, retry must keep segments 0 & 1 completed
    db = SessionLocal()
    try:
        job = db.get(ProcessingJob, job_id)
        seg2 = (
            db.query(VideoSegment)
            .filter(VideoSegment.job_id == job_id, VideoSegment.segment_index == 2)
            .first()
        )
        seg2.status = "failed"
        job.status = "failed"
        job.error_message = "Simulated transient worker crash on final segment"
        db.commit()
    finally:
        db.close()

    retry_resp = client.post(f"/api/v1/jobs/{job_id}/retry", headers=headers)
    assert retry_resp.status_code == 200, retry_resp.text
    retried = retry_resp.json()
    assert retried["status"] == "completed"
    assert retried["retry_count"] == 1
    assert retried["completed_segments"] == 3


def test_youtube_analyze_with_mocked_metadata_and_captions(client_and_db, monkeypatch: pytest.MonkeyPatch):
    client, _SessionLocal, _tmp_path = client_and_db
    headers, project_id = _register_and_auth_headers(client)

    from app.api.routes import videos as videos_route
    from app.workers import tasks as worker_tasks

    mock_meta = YouTubeMetadataResult(
        video_id="dQw4w9WgXcQ",
        canonical_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="10-Hour Deep Systems Architecture Course",
        channel_name="Systems Academy",
        channel_id="UC_TEST",
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        duration_seconds=7200.0,
        original_language="en",
        available_captions=[
            CaptionTrackInfo(
                language_code="en",
                language_name="English",
                is_auto_generated=False,
                base_url="https://example.com/captions.xml",
            )
        ],
        media_access_status="captions_available",
        requires_authorized_upload=False,
    )

    monkeypatch.setattr(videos_route, "fetch_youtube_metadata", lambda vid, url: mock_meta)
    monkeypatch.setattr(worker_tasks, "fetch_youtube_metadata", lambda vid, url: mock_meta)
    monkeypatch.setattr(
        worker_tasks,
        "fetch_public_caption_cues",
        lambda _url: [
            {"start_seconds": 10.0, "end_seconds": 15.0, "text": "Welcome to distributed systems."},
            {"start_seconds": 350.0, "end_seconds": 360.0, "text": "Segment two begins here."},
        ],
    )

    val_resp = client.post(
        "/api/v1/videos/validate-youtube",
        headers=headers,
        json={"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
    )
    assert val_resp.status_code == 200
    assert val_resp.json()["valid"] is True
    assert val_resp.json()["duration_formatted"] == "02:00:00"

    analyze_resp = client.post(
        "/api/v1/videos/analyze-youtube",
        headers=headers,
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "target_language": "en",
            "project_id": project_id,
            "audio_chunk_seconds": 300,
            "frame_interval_seconds": 60,
        },
    )
    assert analyze_resp.status_code == 201, analyze_resp.text
    vid = analyze_resp.json()["id"]
    detail = client.get(f"/api/v1/videos/{vid}", headers=headers).json()
    assert detail["status"] == "completed"
    # 7200s / 300s = 24 segments
    assert detail["latest_job"]["total_segments"] == 24
    assert detail["segments"][0]["caption_excerpt"] == "Welcome to distributed systems."
    assert detail["segments"][1]["caption_excerpt"] == "Segment two begins here."
