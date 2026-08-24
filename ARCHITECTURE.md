# Architecture Documentation

This document describes the high-level design, component boundaries, data flow, and critical safeguards of the **Meeting & Channel Intelligence Agent**.

## Component Topology

The system is constructed as a decoupled Fullstack application consisting of:
1. **React SPA Frontend**: Client interface using state-based SPA routing and fetch-based requests.
2. **FastAPI Backend Services**: Structured REST API layer providing validation and ingestion execution.
3. **SQLite & FTS5 Database**: Persistent storage engine for normal structured relations and high-performance full-text search indexing.

```mermaid
graph TD
    React[React Frontend] -->|HTTP REST / CORS| FastAPI[FastAPI Routers]
    
    subgraph FastAPI Backend App
        FastAPI --> IngestService[IngestionService]
        FastAPI --> ConsentService[ConsentService]
        FastAPI --> ExtractionService[ExtractionService]
        FastAPI --> ReviewService[ReviewService]
        FastAPI --> TrackerWrite[TrackerWriteService]
        FastAPI --> QAService[QAService]
        FastAPI --> ChatIngest[ChatIngestionService]
    end

    subgraph Adapters & Connectors
        ExtractionService --> LLMAdapter[LLMAdapter / Gemini]
        QAService --> LLMAdapter
        ChatIngest --> LLMAdapter
        TrackerWrite --> TrackerAdapter[MockTrackerAdapter]
    end

    subgraph Data Store
        IngestService --> SQLite[(SQLite DB)]
        ConsentService --> SQLite
        TrackerAdapter --> SQLite
        QAService --> FTS5[FTS5 Search Virtual Table]
    end
```

## Primary Data Flows

### 1. Ingestion & Normalization Flow
```
[Transcript File / Input]
       ↓
[ConsentService Check] ------------(Consent = False)------------→ [Persist Refusal & Stop]
       ↓ (Consent = True)
[IngestionService Normalization]
       ↓ (Validate Speaker/Timestamp/Ordering)
[Persist Source and Segment Records in SQLite Database]
```

### 2. Action/Decision/Risk Extraction Flow
```
[Trigger Extraction Run]
       ↓
[Fetch Normalized Segments from SQLite]
       ↓
[Send Context to LLMAdapter (Gemini/Mock)]
       ↓
[Parse structured output into Pydantic Candidate schemas]
       ↓
[Verify Evidence Quotes using Verbatim Match against Segments] --(Mismatch)--> [Retry once / Drop if invalid]
       ↓ (Valid Grounding)
[Store finding in extractions table as PENDING]
```

### 3. Human Review & Tracker Flow
```
[Human Review Queue (PENDING extractions)]
       ↓
[Approve / Edit + Approve / Reject Action]
       ↓ (Verify Status is APPROVED in Service-Layer Safeguard)
[TrackerWriteService]
       ↓
[MockTrackerAdapter writes to tracker_items relation]
       ↓
[Idempotency constraint handles duplicate extraction_id]
```

## Security Safeguards

- **Consent Enforcement Gate**: Checked in the backend immediately before invoking any LLM APIs. If `consent` is `False`, no data is sent to external LLMs and processing is halted.
- **Evidence Verification Grounding**: To prevent AI hallucinations, the `EvidenceValidator` performs verbatim check retries. Extracted evidence quotes must match a transcript segment exactly, or the candidate finding is rejected.
- **Human-in-the-Loop Review**: Extractions remain in a `PENDING` state. Only after a manual `Approve` or `Edit + Approve` request is the action candidate dispatched to the tracker.
- **Tracker Approval Enforcement**: The tracker service layer actively blocks write attempts for any extraction that is still in `PENDING` or `REJECTED` state.
