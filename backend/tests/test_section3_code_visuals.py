import io
import subprocess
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
from app.services.code.detector_and_explainer import detect_programming_language
from app.services.media_tools import get_ffmpeg_executable
from app.services.video.metadata import CaptionTrackInfo, YouTubeMetadataResult


@pytest.fixture()
def client_and_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_sec3.db"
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
        yield client, tmp_path

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dev@videomind.ai",
            "full_name": "Dev Mentor",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_test_video(path: Path, duration_seconds: int = 25) -> Path:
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
        f"testsrc=size=320x240:rate=5:duration={duration_seconds}",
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
    assert proc.returncode == 0
    return path


def test_programming_language_detection_python_java_react_ml_genai():
    assert detect_programming_language("def add(a, b):\n    return a + b") == "python"
    assert (
        detect_programming_language(
            'public class Main { public static void main(String[] args) { System.out.println("Hi"); } }'
        )
        == "java"
    )
    assert (
        detect_programming_language(
            'import React, { useState } from "react";\nexport default function App() { const [x, setX] = useState(0); }'
        )
        == "react"
    )
    assert detect_programming_language("model = torch.nn.Linear(128, 10)") == "python (ml/dl)"
    assert (
        detect_programming_language("agent = AgentExecutor(tools=tools, llm=llm) # LangChain")
        == "python (genai/agentic)"
    )


def test_multilingual_python_code_extraction_teaching_style_and_docx_export(
    client_and_db, monkeypatch: pytest.MonkeyPatch
):
    client, _ = client_and_db
    headers = _auth_headers(client)

    from app.api.routes import videos as videos_route
    from app.workers import tasks as worker_tasks

    mock_meta = YouTubeMetadataResult(
        video_id="dQw4w9WgXcQ",
        canonical_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="Python Functions & Neural Network Architecture Tutorial",
        channel_name="AI Coding Lab",
        channel_id="UC_AI",
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        duration_seconds=300.0,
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
            "text": "```python\ndef add(a, b):\n    return a + b\n\nprint(add(10, 20))\n```",
        },
        {
            "start_seconds": 30.0,
            "end_seconds": 60.0,
            "text": "```java\npublic class Demo {\n    public static void main(String[] args) {\n        System.out.println(30);\n    }\n}\n```",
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
        },
    )
    assert created.status_code == 201
    video_id = created.json()["id"]

    # Analyze code in Marathi + pasted React snippet
    cv_resp = client.post(
        f"/api/v1/videos/{video_id}/code-visuals/analyze",
        headers=headers,
        json={
            "target_language": "mr",
            "source_code_snippet": 'import React, { useState } from "react";\nexport default function Counter() { return <div>Hi</div>; }',
        },
    )
    assert cv_resp.status_code == 200, cv_resp.text
    cv = cv_resp.json()
    assert len(cv["code_blocks"]) == 3  # Uploaded React + Python + Java

    py_block = next(b for b in cv["code_blocks"] if b["programming_language"] == "python")
    # Original code must remain in English/Python syntax
    assert "def add(a, b):" in py_block["original_code"]
    assert py_block["explanation"]["input_output"]["output"] == "30"
    assert len(py_block["explanation"]["line_by_line_explanation"]) == 4
    assert "teaching_sequence" in py_block["explanation"]

    # Export DOCX and verify it parses as a real Word document
    docx_resp = client.get(f"/api/v1/videos/{video_id}/export-docx?lang=mr", headers=headers)
    assert docx_resp.status_code == 200
    doc = Document(io.BytesIO(docx_resp.content))
    full_doc_text = "\n".join(p.text for p in doc.paragraphs)
    assert "VideoMind AI" in full_doc_text
    assert "def add(a, b):" in full_doc_text


def test_visual_frame_extraction_dedup_and_marathi_neural_network_explanation(client_and_db):
    client, tmp_path = client_and_db
    headers = _auth_headers(client)

    vid_path = _create_test_video(tmp_path / "nn_diagram.mp4", duration_seconds=25)
    with open(vid_path, "rb") as fh:
        uploaded = client.post(
            "/api/v1/videos/upload",
            headers=headers,
            data={
                "title": "Neural Network Architecture Diagram Lecture",
                "target_language": "mr",
                "authorization_confirmed": "true",
                "audio_chunk_seconds": "30",
                "frame_interval_seconds": "5",
            },
            files={"file": ("nn_diagram.mp4", fh, "video/mp4")},
        )
    assert uploaded.status_code == 201, uploaded.text
    video_id = uploaded.json()["id"]

    # Request visual extraction (with dedup across identical synthetic frames)
    cv_resp = client.post(
        f"/api/v1/videos/{video_id}/code-visuals/analyze",
        headers=headers,
        json={
            "target_language": "mr",
            "image_options": {
                "extract_important_images": True,
                "extract_diagrams": True,
                "enable_image_explanation": True,
            },
        },
    )
    assert cv_resp.status_code == 200, cv_resp.text
    visuals = cv_resp.json()["visuals"]
    # Identical synthetic testsrc frames should be deduplicated cleanly
    assert len(visuals) >= 1
    assert visuals[0]["figure_number"] == 1
    assert visuals[0]["image_download_url"] is not None
    assert "component_wise_explanation" in visuals[0]["explanation"]
