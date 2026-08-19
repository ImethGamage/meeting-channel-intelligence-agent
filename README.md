# Meeting & Channel Intelligence Agent - Phase 1

This repository contains Phase 1 of the **Meeting & Channel Intelligence Agent** project for the DigitalT3 AI Fullstack Engineer Internship take-home interview.

Phase 1 establishes a clean, minimal, layered FastAPI application that implements raw transcript validation, a compliance consent gate, and ordered segment normalization without database or LLM integration.

## Folder Structure

```
backend/
    app/
        main.py
        routers/
            __init__.py
            sources.py
        services/
            __init__.py
            consent_service.py
            ingestion_service.py
        schemas/
            __init__.py
            source_schemas.py
    tests/
        test_consent.py
        test_ingestion.py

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
python -m pytest
```

### 3. Start the Backend Server
Run the FastAPI development server:
```bash
uvicorn backend.app.main:app --reload
```
The server will start at `http://127.0.0.1:8000`. You can access the interactive API docs at `http://127.0.0.1:8000/docs`.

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
Accepts transcript content and metadata.

#### Flow:
1. **FastAPI Router**: Receives request and triggers Pydantic schema validation.
2. **Pydantic Validation**: Ensures fields like `title`, `date`, `participants`, and `consent` are properly structured and typed.
3. **Consent Service**: Verifies compliance consent is explicitly set to `True`. If `False`, stops execution instantly, raising `ConsentRefusedError` (HTTP 403 Forbidden).
4. **Ingestion Service**: Parses the transcript line-by-line using structured regular expressions. If any line is malformed, raises `MalformedTranscriptError` (HTTP 400 Bad Request). Normalizes text into structured, ordered segments with sequential indices.
5. **Response**: Returns a `201 Created` code containing the metadata and normalized transcript segments.
