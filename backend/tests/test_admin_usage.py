from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import database as db_module
from app.core.config import get_settings
from app.main import app
from app.models import Base
from app.services.usage_tracker import record_api_usage


@pytest.fixture()
def client_and_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_admin.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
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


def test_admin_api_usage_and_quota_remaining(client_and_db: TestClient):
    client = client_and_db
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "admin@videomind.ai",
            "full_name": "Admin User",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    record_api_usage("gemini", "gemini-2.0-flash", "llm_json", input_tokens=200, output_tokens=150, total_tokens=350)
    record_api_usage("openai", "gpt-4o-mini", "llm_json", input_tokens=100, output_tokens=50, total_tokens=150)

    res = client.get("/api/v1/admin/api-usage", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    gemini = next(p for p in data["providers"] if p["provider"] == "gemini")
    assert gemini["requests_used_today"] == 1
    assert gemini["tokens_used_today"] == 350
    assert gemini["requests_remaining_today"] == gemini["requests_limit_daily"] - 1
    assert gemini["tokens_remaining_today"] == gemini["tokens_limit_daily"] - 350
    assert len(data["recent_logs"]) == 2

    upd = client.put(
        "/api/v1/admin/api-limits",
        headers=headers,
        json={"provider": "gemini", "requests_limit_daily": 2000, "tokens_limit_daily": 500000},
    )
    assert upd.status_code == 200

    res2 = client.get("/api/v1/admin/api-usage", headers=headers).json()
    gemini2 = next(p for p in res2["providers"] if p["provider"] == "gemini")
    assert gemini2["requests_remaining_today"] == 1999
    assert gemini2["tokens_remaining_today"] == 499650
