import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.schemas.source_schemas import MeetingMetadata
from backend.app.services.consent_service import ConsentService, ConsentRefusedError

client = TestClient(app)

def test_consent_service_allows_true():
    """Verify that ConsentService allows processing when consent is True."""
    service = ConsentService()
    metadata = MeetingMetadata(
        title="Valid Meeting",
        date="2026-08-19",
        participants=["Sarah", "John"],
        consent=True
    )
    # Should not raise any error
    service.verify_consent(metadata)

def test_consent_service_refuses_false():
    """Verify that ConsentService raises ConsentRefusedError when consent is False."""
    service = ConsentService()
    metadata = MeetingMetadata(
        title="No Consent Meeting",
        date="2026-08-19",
        participants=["Sarah", "John"],
        consent=False
    )
    with pytest.raises(ConsentRefusedError) as exc_info:
        service.verify_consent(metadata)
    assert "consent was not explicitly granted" in str(exc_info.value)

def test_api_refuses_consent_false():
    """Verify that POST /sources returns 403 Forbidden when consent is False."""
    payload = {
        "metadata": {
            "title": "No Consent Meeting",
            "date": "2026-08-19",
            "participants": ["Sarah", "John"],
            "consent": False
        },
        "transcript": "[00:01:00] Sarah: Hello world"
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 403
    assert "consent was not explicitly granted" in response.json()["detail"]
