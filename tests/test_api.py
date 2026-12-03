from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app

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

@patch("app.services.gemini.gemini_service.generate_text")
def test_document_upload_and_analysis(mock_gen):
    mock_gen.return_value = "Summary: Key metric is 42%."
    upload = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"Project report: Key metric is 42%.", "text/plain")},
    )
    assert upload.status_code == 200
    doc_id = upload.json()["id"]

    analysis = client.post(
        "/api/documents/analyze",
        json={"document_ids": [doc_id], "task": "summarize"},
    )
    assert analysis.status_code == 200
    assert "42%" in analysis.json()["result"]
