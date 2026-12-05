from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import database as db_module
from app.core.config import get_settings
from app.main import app
from app.models import Base
from app.services.ai.language_detector import detect_language
from app.services.ai.speech_to_text import UtteranceItem
from app.services.ai.transcript_processor import stitch_and_validate_transcript
from app.services.ai.translator import translate_text
from app.services.video.metadata import CaptionTrackInfo, YouTubeMetadataResult
from app.services.video.timestamps import format_timestamp


@pytest.fixture()
def client_and_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_sec2.db"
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
        yield client, TestSessionLocal

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "student@videomind.ai",
            "full_name": "Priya Kulkarni",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_language_detection_and_technical_term_preservation_en_mr_hi():
    assert detect_language("नमस्कार विद्यार्थी मित्रांनो, आज आपण FastAPI शिकणार आहोत.") == "mr"
    assert detect_language("नमस्ते दोस्तों, आज हम Python और PostgreSQL सीखेंगे।") == "hi"
    assert detect_language("Welcome to distributed systems with Redis and Celery.") == "en"

    # English -> Marathi preserving technical terms and complexity notation
    en_sentence = "FastAPI uses PostgreSQL and O(log n) indexing with JWT authentication."
    mr_translated = translate_text(
        en_sentence,
        target_language="mr",
        source_language="en",
        preserve_terms=["FastAPI", "PostgreSQL", "JWT"],
    )
    assert "FastAPI" in mr_translated
    assert "PostgreSQL" in mr_translated
    assert "O(log n)" in mr_translated
    assert "JWT" in mr_translated

    # Hindi -> English preserving technical terms
    hi_sentence = "आज हम Redis और Celery का उपयोग करके async queue बनाएंगे।"
    en_translated = translate_text(
        hi_sentence,
        target_language="en",
        source_language="hi",
        preserve_terms=["Redis", "Celery"],
    )
    assert "Redis" in en_translated
    assert "Celery" in en_translated


def test_long_video_transcript_stitching_dedup_and_coverage_validation():
    # Simulate 10-hour video (120 chunks of 300s each) with boundary duplicate and unclear marker
    utterances: list[UtteranceItem] = []
    for seg_idx in range(120):
        start_s = seg_idx * 300.0 + 5.0
        end_s = start_s + 20.0
        utterances.append(
            UtteranceItem(
                segment_index=seg_idx,
                start_seconds=start_s,
                end_seconds=end_s,
                start_timestamp=format_timestamp(start_s),
                end_timestamp=format_timestamp(end_s),
                speaker_label="Instructor",
                original_text=f"Segment {seg_idx} explains FastAPI worker checkpointing.",
                is_unclear=(seg_idx == 10),
                confidence=0.45 if seg_idx == 10 else 0.96,
                technical_terms=["FastAPI"],
            )
        )
        # Inject an overlapping duplicate across segment boundary
        if seg_idx == 0:
            utterances.append(
                UtteranceItem(
                    segment_index=1,
                    start_seconds=start_s + 3.0,
                    end_seconds=end_s + 3.0,
                    start_timestamp=format_timestamp(start_s + 3.0),
                    end_timestamp=format_timestamp(end_s + 3.0),
                    speaker_label="Instructor",
                    original_text=f"Segment {seg_idx} explains FastAPI worker checkpointing.",
                )
            )

    stitched, report = stitch_and_validate_transcript(
        utterances, expected_segment_indices=list(range(120))
    )
    assert report.is_complete is True
    assert report.coverage_percent == 100.0
    assert report.duplicate_utterances_removed == 1
    assert report.unclear_utterance_count == 1
    assert len(stitched) == 120

    # Verify missing segment detection blocks false completeness
    partial = [u for u in stitched if u.segment_index != 55]
    _, partial_report = stitch_and_validate_transcript(
        partial, expected_segment_indices=list(range(120))
    )
    assert partial_report.is_complete is False
    assert partial_report.completeness_status == "incomplete_missing_segments"
    assert 55 in partial_report.missing_segment_indices


def test_section2_end_to_end_chapters_summaries_teaching_style_and_marathi_translation(
    client_and_db, monkeypatch: pytest.MonkeyPatch
):
    client, _ = client_and_db
    headers = _auth_headers(client)

    from app.api.routes import videos as videos_route
    from app.workers import tasks as worker_tasks

    mock_meta = YouTubeMetadataResult(
        video_id="dQw4w9WgXcQ",
        canonical_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="Backend Architecture with FastAPI and Redis",
        channel_name="Tech Instructor",
        channel_id="UC_TECH",
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        duration_seconds=900.0,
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
    cues = [
        {
            "start_seconds": 5.0,
            "end_seconds": 25.0,
            "text": "Instructor: Welcome! Today we introduce Redis because we need fast background queues.",
        },
        {
            "start_seconds": 30.0,
            "end_seconds": 60.0,
            "text": "Redis is an in-memory key-value store. For example, Celery uses Redis as a broker.",
        },
        {
            "start_seconds": 310.0,
            "end_seconds": 350.0,
            "text": "Why do we segment long videos? Segmenting keeps memory flat for 10-hour videos.",
        },
        {
            "start_seconds": 620.0,
            "end_seconds": 660.0,
            "text": "In conclusion, FastAPI and Celery with PostgreSQL provide reliable checkpoints.",
        },
    ]

    monkeypatch.setattr(videos_route, "fetch_youtube_metadata", lambda vid, url: mock_meta)
    monkeypatch.setattr(worker_tasks, "fetch_youtube_metadata", lambda vid, url: mock_meta)
    monkeypatch.setattr(worker_tasks, "fetch_public_caption_cues", lambda _url: cues)

    created = client.post(
        "/api/v1/videos/analyze-youtube",
        headers=headers,
        json={
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "target_language": "mr",
            "audio_chunk_seconds": 300,
            "frame_interval_seconds": 60,
        },
    )
    assert created.status_code == 201, created.text
    video_id = created.json()["id"]

    # Fetch Section 2 AI Analysis (in Marathi + English)
    analysis_resp = client.get(f"/api/v1/videos/{video_id}/analysis", headers=headers)
    assert analysis_resp.status_code == 200, analysis_resp.text
    analysis = analysis_resp.json()
    assert analysis["is_complete"] is True
    assert analysis["coverage_percent"] == 100.0
    assert len(analysis["chapters"]) >= 2

    # Verify all 8 summary modes exist
    summaries = analysis["summaries"]
    for key in (
        "quick_summary",
        "detailed_summary",
        "complete_summary",
        "chapter_wise_summary",
        "topic_wise_summary",
        "study_notes",
        "important_points",
        "interview_preparation",
    ):
        assert key in summaries

    # Verify Instructor Teaching Style 9-part sequence & attribution boundary
    teaching = analysis["teaching"]
    assert len(teaching["topics"]) >= 2
    first_topic = teaching["topics"][0]
    assert "instructor_original_explanation" in first_topic
    assert "ai_additional_explanation" in first_topic
    assert "ai_simplified_example" in first_topic
    assert len(teaching["style_views"]) == 6

    # Verify Full Transcript (Original + Translated to Marathi)
    transcript_resp = client.get(
        f"/api/v1/videos/{video_id}/transcript?lang=mr", headers=headers
    )
    assert transcript_resp.status_code == 200, transcript_resp.text
    tr = transcript_resp.json()
    assert tr["total_utterances"] == 4
    assert tr["target_language"] == "mr"
    assert "Redis" in tr["full_translated_transcript"]
    assert "PostgreSQL" in tr["full_translated_transcript"]
