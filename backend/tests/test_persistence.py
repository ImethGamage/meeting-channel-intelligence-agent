import os
import pytest
import sqlite3
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import get_db, init_db, get_db_connection
from backend.app.schemas.source_schemas import MeetingMetadata, Segment, StoredSourceSummary, StoredSourceResponse
from backend.app.services.source_persistence_service import SourcePersistenceService

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client

def test_db_initialization_creates_tables():
    """1. Verify database initialization creates the expected tables."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row["name"] for row in cursor.fetchall()]
        
        assert "sources" in tables
        assert "segments" in tables
        assert "extractions" in tables
        assert "tracker_items" in tables
        assert "audit_logs" in tables
    finally:
        conn.close()

def test_valid_consent_true_persisted(client):
    """2. Valid consent=true source is persisted."""
    payload = {
        "metadata": {
            "title": "Meeting True",
            "date": "2026-08-21",
            "participants": ["Alice", "Bob"],
            "consent": True
        },
        "transcript": "[00:01:00] Alice: Welcome to the test."
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    source_id = data["source_id"]
    
    # Verify persistence using db connection directly
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources WHERE id = ?;", (source_id,))
        row = cursor.fetchone()
        assert row is not None
        assert row["title"] == "Meeting True"
        assert row["status"] == "ingested"
        assert row["consent"] == 1
    finally:
        conn.close()

def test_normalized_segments_persisted(client):
    """3. Normalized segments are persisted."""
    payload = {
        "metadata": {
            "title": "Segments Test",
            "date": "2026-08-21",
            "participants": ["Alice", "Bob"],
            "consent": True
        },
        "transcript": "[00:01:00] Alice: Segment one.\n[00:02:00] Bob: Segment two."
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 201
    source_id = response.json()["source_id"]
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM segments WHERE source_id = ? ORDER BY order_index ASC;", (source_id,))
        rows = cursor.fetchall()
        assert len(rows) == 2
        assert rows[0]["speaker"] == "Alice"
        assert rows[0]["text"] == "Segment one."
        assert rows[1]["speaker"] == "Bob"
        assert rows[1]["text"] == "Segment two."
    finally:
        conn.close()

def test_segment_order_preserved(client):
    """4. Segment order is preserved after retrieval."""
    payload = {
        "metadata": {
            "title": "Order Test",
            "date": "2026-08-21",
            "participants": ["Alice", "Bob"],
            "consent": True
        },
        "transcript": "[00:01:00] Alice: First.\n[00:02:00] Bob: Second.\n[00:03:00] Alice: Third."
    }
    response = client.post("/sources", json=payload)
    source_id = response.json()["source_id"]
    
    # Retrieve via API
    get_response = client.get(f"/sources/{source_id}")
    assert get_response.status_code == 200
    data = get_response.json()
    
    assert data["segments"][0]["order_index"] == 0
    assert data["segments"][0]["text"] == "First."
    assert data["segments"][1]["order_index"] == 1
    assert data["segments"][1]["text"] == "Second."
    assert data["segments"][2]["order_index"] == 2
    assert data["segments"][2]["text"] == "Third."

def test_every_segment_has_correct_source_id(client):
    """5. Every saved segment has the correct source_id."""
    payload = {
        "metadata": {
            "title": "Source ID Test",
            "date": "2026-08-21",
            "participants": ["Alice"],
            "consent": True
        },
        "transcript": "[00:01:00] Alice: Single line."
    }
    response = client.post("/sources", json=payload)
    source_id = response.json()["source_id"]
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM segments WHERE source_id = ?;", (source_id,))
        rows = cursor.fetchall()
        for row in rows:
            assert row["source_id"] == source_id
            assert row["id"].startswith("seg_")
    finally:
        conn.close()

def test_get_sources_returns_stored_sources(client):
    """6. GET /sources returns stored sources."""
    # List before adding
    list_res = client.get("/sources")
    assert list_res.status_code == 200
    initial_count = len(list_res.json())
    
    # Add one
    payload = {
        "metadata": {
            "title": "Sources List Test",
            "date": "2026-08-21",
            "participants": ["Alice"],
            "consent": True
        },
        "transcript": "[00:01:00] Alice: Hi"
    }
    client.post("/sources", json=payload)
    
    list_res = client.get("/sources")
    assert list_res.status_code == 200
    assert len(list_res.json()) == initial_count + 1
    titles = [s["title"] for s in list_res.json()]
    assert "Sources List Test" in titles

def test_get_source_by_id_returns_correct_details(client):
    """7. GET /sources/{id} returns correct source + segments."""
    payload = {
        "metadata": {
            "title": "Direct Get Test",
            "date": "2026-08-21",
            "participants": ["Bob"],
            "consent": True
        },
        "transcript": "[00:05:00] Bob: Direct retrieve test."
    }
    post_res = client.post("/sources", json=payload)
    source_id = post_res.json()["source_id"]
    
    get_res = client.get(f"/sources/{source_id}")
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["id"] == source_id
    assert data["title"] == "Direct Get Test"
    assert len(data["segments"]) == 1
    assert data["segments"][0]["speaker"] == "Bob"

def test_unknown_source_id_returns_404(client):
    """8. Unknown source ID returns 404."""
    response = client.get("/sources/src_non_existent_id")
    assert response.status_code == 404

def test_consent_false_stores_no_transcript_segments_and_no_text(client):
    """9 & 10. consent=false stores no transcript segments and no transcript text."""
    payload = {
        "metadata": {
            "title": "No Consent Persistence",
            "date": "2026-08-21",
            "participants": ["Alice"],
            "consent": False
        },
        "transcript": "[00:01:00] Alice: Should not be saved."
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 403
    
    # Even if 403 is returned, minimal refusal is saved. Let's find the refused source ID.
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources WHERE status = 'refused';")
        refused_sources = cursor.fetchall()
        assert len(refused_sources) > 0
        refused_id = refused_sources[0]["id"]
        
        # Verify no segments are stored for this source ID
        cursor.execute("SELECT * FROM segments WHERE source_id = ?;", (refused_id,))
        segments = cursor.fetchall()
        assert len(segments) == 0
        
        # Verify that no transcript text exists in the database
        cursor.execute("SELECT * FROM sources WHERE id = ?;", (refused_id,))
        refused_source = cursor.fetchone()
        assert refused_source is not None
        assert refused_source["title"] == "No Consent Persistence"
        assert "Should not be saved" not in str(dict(refused_source))
    finally:
        conn.close()

def test_malformed_transcript_does_not_create_partial_source(client):
    """11. Malformed transcript does not create a partially saved source."""
    payload = {
        "metadata": {
            "title": "Malformed Failure Test",
            "date": "2026-08-21",
            "participants": ["Alice"],
            "consent": True
        },
        "transcript": "Malformed straight away"
    }
    response = client.post("/sources", json=payload)
    assert response.status_code == 400
    
    # Verify no source with title "Malformed Failure Test" was persisted
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources WHERE title = 'Malformed Failure Test';")
        row = cursor.fetchone()
        assert row is None
    finally:
        conn.close()

def test_source_and_segment_writes_transactional(client):
    """12. Source + segment writes are transactional where practical."""
    # We will test that if segment insert fails, the source is rolled back.
    # To simulate a segment insert failure, we can write a mock segment list where one segment
    # violates database rules (e.g. duplicate segment ID).
    service = SourcePersistenceService()
    conn = get_db_connection()
    
    metadata = MeetingMetadata(
        title="Transaction Rollback Test",
        date="2026-08-21",
        participants=["Alice"],
        consent=True
    )
    
    source_id = "src_tx_test"
    
    # Create two segments, one with an invalid structure or duplicate ID
    segments = [
        Segment(id="seg_dup", speaker="Alice", timestamp="00:01:00", text="Valid segment", order_index=0),
        Segment(id="seg_dup", speaker="Alice", timestamp="00:02:00", text="Duplicate ID segment will fail database primary key constraint", order_index=1)
    ]
    
    # Try saving
    with pytest.raises(sqlite3.IntegrityError):
        service.save_ingested_source(conn, source_id, metadata, segments)
        
    # Check that because of rollback, the source table does NOT have "src_tx_test"
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sources WHERE id = ?;", (source_id,))
    assert cursor.fetchone() is None
    conn.close()
