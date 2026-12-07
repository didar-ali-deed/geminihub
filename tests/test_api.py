from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.routers import chat as chat_router
from app.services.gemini import GeminiServiceError

TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch):
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(chat_router, "SessionLocal", TestingSessionLocal)
    yield
    app.dependency_overrides.clear()


client = TestClient(app)


def test_health_endpoint():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "selected_model" in data


@patch("app.services.gemini.gemini_service.list_available_models")
def test_list_models(mock_models):
    mock_models.return_value = [{"id": "gemini-2.5-flash", "display_name": "Gemini 2.5 Flash"}]
    res = client.get("/api/models")
    assert res.status_code == 200
    assert res.json()["connected"] is True
    assert res.json()["models"][0]["id"] == "gemini-2.5-flash"


@patch("app.services.gemini.gemini_service.list_available_models")
def test_select_model_validation(mock_models, monkeypatch):
    monkeypatch.setattr("app.services.gemini.gemini_service.api_key", "test-key")
    mock_models.return_value = [{"id": "gemini-2.5-flash", "display_name": "Gemini 2.5 Flash"}]

    bad_chars = client.post("/api/models/select", json={"model": "<script>alert(1)</script>"})
    assert bad_chars.status_code == 422

    unavailable = client.post("/api/models/select", json={"model": "nonexistent-model"})
    assert unavailable.status_code == 400

    valid = client.post("/api/models/select", json={"model": "gemini-2.5-flash"})
    assert valid.status_code == 200
    assert valid.json()["selected_model"] == "gemini-2.5-flash"


@patch("app.services.gemini.gemini_service.generate_text")
def test_chat_and_persistence(mock_gen):
    mock_gen.return_value = "Hello from Gemini!"
    res = client.post("/api/chat", json={"message": "Hi"})
    assert res.status_code == 200
    body = res.json()
    assert body["response"] == "Hello from Gemini!"
    session_id = body["session_id"]

    hist = client.get(f"/api/sessions/{session_id}/messages")
    assert hist.status_code == 200
    assert len(hist.json()) == 2

    deleted = client.delete(f"/api/sessions/{session_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/sessions/{session_id}/messages").status_code == 404


@patch("app.services.gemini.gemini_service.generate_text")
def test_chat_error_does_not_leave_orphan_message(mock_gen):
    mock_gen.return_value = "First reply"
    first = client.post("/api/chat", json={"message": "First"})
    assert first.status_code == 200
    session_id = first.json()["session_id"]

    mock_gen.side_effect = GeminiServiceError("Rate limited", status_code=429)
    failed = client.post("/api/chat", json={"session_id": session_id, "message": "Second"})
    assert failed.status_code == 429

    hist = client.get(f"/api/sessions/{session_id}/messages")
    assert hist.status_code == 200
    assert len(hist.json()) == 2


@patch("app.services.gemini.gemini_service.stream_text")
def test_chat_stream_persistence(mock_stream):
    mock_stream.return_value = iter(["Hello ", "world!"])
    res = client.post("/api/chat/stream", json={"message": "Stream hi"})
    assert res.status_code == 200
    assert '"type": "meta"' in res.text
    assert '"text": "Hello "' in res.text
    assert '"type": "done"' in res.text

    sessions = client.get("/api/sessions").json()
    assert len(sessions) == 1
    msgs = client.get(f"/api/sessions/{sessions[0]['id']}/messages").json()
    assert [m["content"] for m in msgs] == ["Stream hi", "Hello world!"]


@patch("app.services.gemini.gemini_service.generate_text")
def test_studio_endpoints(mock_gen):
    mock_gen.return_value = "Studio output"

    r1 = client.post("/api/writing/generate", json={"tool_type": "email", "topic": "Project update"})
    assert r1.status_code == 200 and r1.json()["result"] == "Studio output"

    r2 = client.post("/api/writing/rewrite", json={"action": "summarize", "text": "Long text here."})
    assert r2.status_code == 200 and r2.json()["result"] == "Studio output"

    r3 = client.post("/api/code/explain", json={"action": "explain", "code_or_prompt": "print(1)"})
    assert r3.status_code == 200 and r3.json()["result"] == "Studio output"

    r4 = client.post("/api/code/debug", json={"code": "1/0", "error_message": "ZeroDivisionError"})
    assert r4.status_code == 200 and r4.json()["result"] == "Studio output"

    r5 = client.post("/api/research", json={"mode": "explore", "query": "RAG evaluation"})
    assert r5.status_code == 200 and r5.json()["result"] == "Studio output"


@patch("app.services.gemini.gemini_service.generate_text")
def test_document_upload_analysis_and_delete(mock_gen):
    mock_gen.return_value = "Summary: Key metric is 42%."

    bad_ext = client.post(
        "/api/documents/upload",
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    upload = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"Project report: Key metric is 42%.", "text/plain")},
    )
    assert upload.status_code == 200
    doc_id = upload.json()["id"]

    missing_q = client.post(
        "/api/documents/analyze",
        json={"document_ids": [doc_id], "task": "qa", "question": "   "},
    )
    assert missing_q.status_code == 422

    analysis = client.post(
        "/api/documents/analyze",
        json={"document_ids": [doc_id], "task": "summarize"},
    )
    assert analysis.status_code == 200
    assert "42%" in analysis.json()["result"]

    deleted = client.delete(f"/api/documents/{doc_id}")
    assert deleted.status_code == 200
    assert client.delete(f"/api/documents/{doc_id}").status_code == 404
