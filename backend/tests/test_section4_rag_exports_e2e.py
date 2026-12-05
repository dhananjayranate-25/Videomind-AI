import io
import zipfile
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import database as db_module
from app.core.config import get_settings
from app.main import app
from app.models import Base
from app.services.video.metadata import CaptionTrackInfo, YouTubeMetadataResult


@pytest.fixture()
def client_and_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_sec4.db"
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
        yield client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "final@videomind.ai",
            "full_name": "Full Integration Tester",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_complete_10h_rag_chatbot_all_exports_and_saved_notes(
    client_and_db, monkeypatch: pytest.MonkeyPatch
):
    client = client_and_db
    headers = _auth_headers(client)

    from app.api.routes import videos as videos_route
    from app.workers import tasks as worker_tasks

    # Simulate a 10-hour (36,000s) multi-chapter Python + RNN + Agentic AI tutorial
    mock_meta = YouTubeMetadataResult(
        video_id="dQw4w9WgXcQ",
        canonical_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="10-Hour Complete Python, RNN & Agentic AI Masterclass",
        channel_name="VideoMind Academy",
        channel_id="UC_VM",
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        duration_seconds=36000.0,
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
            "start_seconds": 15.0,
            "end_seconds": 45.0,
            "text": "Welcome to Chapter 1: Python Fundamentals. ```python\ndef add(a, b):\n    return a + b\nprint(add(10, 20))\n```",
        },
        {
            "start_seconds": 9000.0,  # 02:30:00
            "end_seconds": 9045.0,
            "text": "At 02:30:00 we explain RNN Architecture: Recurrent Neural Networks pass hidden states across time steps.",
        },
        {
            "start_seconds": 18000.0,  # 05:00:00
            "end_seconds": 18045.0,
            "text": "At 05:00:00 we build a FastAPI and Redis background queue for long videos.",
        },
        {
            "start_seconds": 35400.0,  # 09:50:00 (last chapter)
            "end_seconds": 35460.0,
            "text": "In the final chapter at 09:50:00, we conclude with Agentic AI tool-calling and RAG evaluation.",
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
            "audio_chunk_seconds": 1800,  # 30-min chunks -> 20 segments across 10 hours
            "frame_interval_seconds": 300,
        },
    )
    assert created.status_code == 201, created.text
    video_id = created.json()["id"]

    # Extract code blocks & visuals
    cv = client.post(
        f"/api/v1/videos/{video_id}/code-visuals/analyze",
        headers=headers,
        json={"target_language": "mr"},
    )
    assert cv.status_code == 200
    assert len(cv.json()["code_blocks"]) >= 1

    # 1. RAG Chatbot: Exact timestamp at 02:30:00 (RNN Architecture)
    chat1 = client.post(
        f"/api/v1/videos/{video_id}/chat",
        headers=headers,
        json={
            "question": "What did the teacher explain at 02:30:00 about RNN Architecture?",
            "language": "en",
            "mode": "ask_anything",
        },
    )
    assert chat1.status_code == 200, chat1.text
    c1 = chat1.json()
    assert c1["not_found_in_video"] is False
    assert "RNN" in c1["video_based_answer"]
    assert len(c1["sources"]) >= 1
    session_id = c1["session_id"]

    # 2. RAG Chatbot: Follow-up on the last chapter (09:50:00) in Marathi
    chat2 = client.post(
        f"/api/v1/videos/{video_id}/chat",
        headers=headers,
        json={
            "question": "Explain the last chapter",
            "session_id": session_id,
            "language": "mr",
            "mode": "detailed",
        },
    )
    assert chat2.status_code == 200
    assert chat2.json()["not_found_in_video"] is False

    # 3. RAG Chatbot: MCQs & Flashcards modes
    chat3 = client.post(
        f"/api/v1/videos/{video_id}/chat",
        headers=headers,
        json={
            "question": "Generate flashcards for Python and FastAPI",
            "session_id": session_id,
            "language": "en",
            "mode": "flashcards",
        },
    )
    assert chat3.status_code == 200

    # 4. RAG Chatbot: Out-of-scope question clearly flagged as not found in video
    chat_oob = client.post(
        f"/api/v1/videos/{video_id}/chat",
        headers=headers,
        json={
            "question": "What is the recipe for chocolate lava cake in Antarctica?",
            "session_id": session_id,
            "language": "en",
            "mode": "ask_anything",
        },
    )
    assert chat_oob.status_code == 200
    assert chat_oob.json()["not_found_in_video"] is True

    # 5. Saved Notes CRUD
    note_resp = client.post(
        f"/api/v1/videos/{video_id}/notes",
        headers=headers,
        json={
            "title": "RNN Hidden State Key Point",
            "content": "Hidden states carry sequential context across time steps.",
            "timestamp_label": "02:30:00",
        },
    )
    assert note_resp.status_code == 201
    notes_list = client.get(f"/api/v1/videos/{video_id}/notes", headers=headers).json()
    assert len(notes_list) == 1

    # 6. Exports: Complete DOCX, Custom DOCX, PDF, Transcript, Code ZIP, Summary, Chapters, Visuals
    docx_full = client.get(f"/api/v1/videos/{video_id}/export/docx?lang=mr", headers=headers)
    assert docx_full.status_code == 200
    doc = Document(io.BytesIO(docx_full.content))
    assert any("VideoMind AI" in p.text for p in doc.paragraphs)

    docx_custom = client.get(
        f"/api/v1/videos/{video_id}/export/docx?lang=en&sections=overview,code", headers=headers
    )
    assert docx_custom.status_code == 200

    pdf_resp = client.get(f"/api/v1/videos/{video_id}/export/pdf?lang=en", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    code_zip = client.get(f"/api/v1/videos/{video_id}/export/code", headers=headers)
    assert code_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(code_zip.content)) as zf:
        assert len(zf.namelist()) >= 1

    for endpoint in ("transcript", "summary", "chapters", "visuals"):
        r = client.get(f"/api/v1/videos/{video_id}/export/{endpoint}?lang=en", headers=headers)
        assert r.status_code == 200
