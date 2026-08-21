import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.ingestion_service import IngestionService, MalformedTranscriptError

client = TestClient(app)

def test_health_endpoint():
    """Verify that GET /health returns 200 OK and status 'ok'."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_ingestion_service_normalization():
    """Verify that IngestionService correctly normalizes transcripts and preserves segment properties."""
    service = IngestionService()
    raw_text = (
        "[00:01:12] Sarah: We need to finish the API.\n"
        "[00:01:20] John: I'll finish it by Friday.\n"
    )
    segments = service.normalize_transcript(raw_text)
    
    assert len(segments) == 2
    
    assert segments[0].speaker == "Sarah"
    assert segments[0].timestamp == "00:01:12"
    assert segments[0].text == "We need to finish the API."
    assert segments[0].order_index == 0
    
    assert segments[1].speaker == "John"
    assert segments[1].timestamp == "00:01:20"
    assert segments[1].text == "I'll finish it by Friday."
    assert segments[1].order_index == 1

def test_ingestion_service_rejects_malformed():
    """Verify that IngestionService rejects malformed transcripts with MalformedTranscriptError."""
    service = IngestionService()
    raw_text = (
        "[00:01:12] Sarah: We need to finish the API.\n"
        "Missing timestamp and speaker!\n"
    )
    with pytest.raises(MalformedTranscriptError) as exc_info:
        service.normalize_transcript(raw_text)
    assert "is malformed" in str(exc_info.value)

def test_api_accepts_valid_transcript():
    """Verify that POST /sources succeeds with 201 Created and returns correct segments when payload is valid."""
    payload = {
        "metadata": {
            "title": "Project Sync",
            "date": "2026-08-19",
            "participants": ["Sarah", "John"],
            "consent": True
        },
        "transcript": "[00:01:12] Sarah: We need to finish the API.\n[00:01:20] John: I'll finish it by Friday."
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert "source_id" in data
    assert data["source_id"].startswith("src_")
    assert data["metadata"]["title"] == "Project Sync"
    assert len(data["segments"]) == 2
    assert data["segments"][0]["speaker"] == "Sarah"
    assert data["segments"][0]["order_index"] == 0
    assert data["segments"][1]["speaker"] == "John"
    assert data["segments"][1]["order_index"] == 1

def test_api_rejects_malformed_transcript():
    """Verify that POST /sources returns 400 Bad Request when transcript format is malformed."""
    payload = {
        "metadata": {
            "title": "Project Sync",
            "date": "2026-08-19",
            "participants": ["Sarah", "John"],
            "consent": True
        },
        "transcript": "Malformed line directly here"
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 400
    assert "is malformed" in response.json()["detail"]
