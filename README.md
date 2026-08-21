# Meeting & Channel Intelligence Agent - Phase 2A

This repository contains Phase 2A of the **Meeting & Channel Intelligence Agent** project for the DigitalT3 AI Fullstack Engineer Internship take-home interview.

Phase 2A adds SQLite database persistence using Python's built-in `sqlite3` library. The database table structures for sources, segments, extractions, tracker items, and audit logs are initialized automatically upon startup. Transactions and Rollback handling are implemented to ensure transactional updates when writing sources and segments.

## Folder Structure

```
backend/
    app/
        main.py
        database.py
        routers/
            __init__.py
            sources.py
        services/
            __init__.py
            consent_service.py
            ingestion_service.py
            source_persistence_service.py
        schemas/
            __init__.py
            source_schemas.py
    tests/
        conftest.py
        test_consent.py
        test_ingestion.py
        test_persistence.py

sample_data/
    transcripts/
        valid_meeting.txt
        consent_false_meeting.txt
        malformed_meeting.txt

requirements.txt
.gitignore
.env.example
README.md
```

## Getting Started

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Tests
Verify everything is working using pytest:
```bash
$env:PYTHONPATH="."; .venv\Scripts\pytest
```

### 3. Start the Backend Server
Run the FastAPI development server:
```bash
python -m uvicorn backend.app.main:app --reload
```
The server will start at `http://127.0.0.1:8000`. You can access the interactive API docs (Swagger) at `http://127.0.0.1:8000/docs`.

---

## Design and API Flow

### GET /health
Returns a simple health check payload:
```json
{
  "status": "ok"
}
```

### POST /sources
Accepts transcript content and metadata, processes the transcript, and persists it to SQLite database.

#### Flow:
1. **FastAPI Router**: Receives request and triggers Pydantic schema validation.
2. **Consent Service**: Verifies compliance consent is explicitly set to `True`. If `False`, it persists a minimal refusal metadata record into SQLite with `status="refused"` and raises `ConsentRefusedError` (HTTP 403 Forbidden).
3. **Ingestion Service**: Parses the transcript line-by-line using structured regular expressions. If any line is malformed, it raises `MalformedTranscriptError` (HTTP 400 Bad Request) without writing to the database. Normalizes text into structured segments.
4. **Source Persistence Service**: Writes the source record and its segments inside a single SQL transaction (`BEGIN TRANSACTION` and `COMMIT` on success, `ROLLBACK` on database error).
5. **Response**: Returns a `201 Created` code containing the generated `source_id`, metadata, and normalized transcript segments.

### GET /sources
Returns a list of all stored sources summaries (e.g. ID, title, date, participants, consent status, ingestion status, and creation time). It does not return transcript segments.

### GET /sources/{source_id}
Returns the full details of a specific source by its unique ID, including all normalized segments sorted by their `order_index`. If the source ID does not exist, returns `404 Not Found`.
