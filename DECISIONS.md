# Design Decisions & Assumptions

This document lists the architectural trade-offs, design decisions, scope cuts, and assumptions made during the implementation.

## Architectural Trade-offs & Decisions

### 1. SQLite FTS5 instead of Vector Database (RAG)
- **Decision**: Used SQLite's native FTS5 extension to build the cross-source Q&A retrieval engine instead of an external vector store (ChromaDB/Pinecone).
- **Rationale**: For meeting minutes and chat exports, keywords (names, dates, system names) are primary retrieval drivers. An FTS5 virtual table avoids third-party container runtime dependencies, scales up to hundreds of megabytes easily, and is fast and transactionally safe within the same database file.

### 2. Service-Layer Adapter Interfaces
- **Decision**: Developed abstract adapters for both LLM clients (`LLMAdapter`) and task trackers (`TrackerAdapter`).
- **Rationale**: Allows clean swaps between mock/testing providers (like `MockLLMAdapter` and `MockTrackerAdapter`) and real cloud systems (like Google Gemini API or Jira Cloud REST endpoints) without changing the core business logic.

### 3. Verification & Verbatim Match Grounding
- **Decision**: Implemented an automated validation step matching evidence quotes character-for-character against the raw database transcript segments.
- **Rationale**: Prevents LLMs from fabricating evidence. If an LLM returns a hallucinated quote, the validator attempts a retry or drops it, protecting the database from ungrounded findings.

### 4. SPA State-based Tab Routing
- **Decision**: Selected simple, single-component state routing for the React SPA.
- **Rationale**: Avoids adding complex external routing libraries (e.g. `react-router-dom`), keeping the bundle size small, compilation simple, and minimizing path resolution bugs under Windows paths that contain spaces or ampersands.

## Assumptions & Exclusions

- **Consented Data Storage**: In accordance with privacy rules, if consent is refused (`consent = False`), transcript text and segments are never written to the SQLite tables; only the metadata and a refusal note are stored for audit logs.
- **Verification Data Boundary**: We assume the transcript structure conforms to standard speaker/text formats. Malformed transcripts are rejected early during the ingestion phase.
- **Production Integration Exclusions**: Real Slack, Zoom, and Jira integrations are out of scope. Instead, standard synthetic exports and adapter mock implementations are used to demonstrate core workflows.
- **Security & Multi-tenancy**: Authentication, user accounts, and multi-tenant isolation are omitted to focus on agentic accuracy and human-in-the-loop review queues.
