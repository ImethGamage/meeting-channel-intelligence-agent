# Meeting & Channel Intelligence Agent

The **Meeting & Channel Intelligence Agent** is an intelligent assistant designed to convert unstructured meeting transcripts and team chat logs into structured, fully traceable, and audited action items, decisions, and risks. It is built as a complete internship take-home challenge.

## Honest Status Table

| Module/Requirement | Status | Details |
| :--- | :--- | :--- |
| **M1: Ingestion & Normalization** | Done | Line-by-line speaker parsing, timestamp, and order constraints. |
| **M2: Consent Gate** | Done | Prevents LLM analysis and raw transcript storage if consent is False. |
| **M3: Action Extraction** | Done | Pydantic validation, evidence quote mismatch retries, `UNSPECIFIED` fields. |
| **M4: Decision Extraction** | Done | Identifies decided items, excludes proposed/deferred items. |
| **M5: Risk Extraction** | Done | Identifies risks, severities, and affected areas. |
| **M6: Human Review Queue** | Done | PENDING dashboard interface supporting Approve, Reject, and Edit & Approve. |
| **M7: Mock Task Tracker** | Done | `MockTrackerAdapter` writes to `tracker_items` with idempotency controls. |
| **M8: Cross-Source Q&A** | Done | SQLite FTS5 matching combined with LLM grounding and citation lists. |
| **M9: Chat Ingestion & Classification** | Done | Slack export parsing, DM filtering, signal classification (decision/blocker/noise). |
| **M10: Scheduled Digest** | Done | APScheduler triggers digests summarizing only approved actions. |
| **M11: Outcome Record** | Partial | Audit logs table records tracker write logs and event logs. |
| **M12: Follow-up Draft** | Not Built | Excluded as per requirements. |
| **M13: Per-Person Digest** | Not Built | Excluded as per requirements. |

---

## Tech Stack

- **Backend**: Python 3.12, FastAPI, Pydantic, SQLite (FTS5 full-text index).
- **Frontend**: React (Vite-based), Vanilla CSS (Custom styling), native Fetch client API.
- **Evaluation**: Pytest, automated evaluation scripts with a synthetic golden dataset.
- **Scheduler**: APScheduler.

---

## Setup & Running Guide (Fresh Clone)

### 1. Clone & Position
Clone the repository to your local machine.

### 2. Configure Environment
Create a `.env` file in both `backend/` and `frontend/` folders.
- **Backend (`.env`)**:
  ```ini
  DB_PATH=meeting_agent.db
  # GEMINI_API_KEY=YOUR_KEY (Optional: if using GeminiAdapter, defaults to MockLLMAdapter if not configured)
  ```
- **Frontend (`.env`)**:
  ```ini
  VITE_API_BASE_URL=http://localhost:8000
  ```

### 3. Install & Start Backend
From the root directory:
```bash
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --reload
```
The FastAPI Swagger docs will be available at `http://localhost:8000/docs`.

### 4. Install & Start Frontend
From the `frontend/` directory:
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js
```
The React development server runs at `http://localhost:5173`.

---

## Running Tests & Evaluation

### Python Unit Tests
Run the entire backend test suite using Pytest:
```bash
python -m pytest backend/tests -v
```

### Golden Evaluation Script
Evaluate performance metrics against the synthetic golden dataset:
```bash
python evaluation/run_eval.py
```
Evaluation results are saved directly to `evaluation/results/latest_eval_results.json`.

---

## Latest Evaluation Results

*Measured on the committed synthetic golden evaluation dataset:*

- **Action Recall**: 1.00 (100%)
- **Fabricated Quote Count**: 0
- **Owner Attribution Accuracy**: 1.00 (100%)
- **UNSPECIFIED Correctness**: 1.00 (100%)
- **Invented-Date Count**: 0
- **Deferred-Decision Test**: PASS
- **Q&A Retrieval Accuracy**: 5/5
- **NOT_FOUND Correctness**: 1/1
- **Chat Classification Precision**: 1.00 (100%)
- **DM Exclusion Verification**: PASS (0 DM records stored)
- **Approval Enforcement**: PASS

---

## Known Limitations

- **Search Retrieval**: The SQLite FTS5 search index relies on exact character keyword token indexing. It does not perform vector semantic embedding, so questions with heavy paraphrasing might miss matches.
- **Database Scope**: Local SQLite file storage is designed for single-user development and does not support high-concurrency enterprise workloads.
- **Integrations**: Integrations for Slack, Jira, Zoom, and Teams use mock adapters rather than real external network API endpoints.
- **Authentication**: Authentication, multi-tenant isolation, and JWT session handling are omitted as per prompt guidelines.

---

## AI Assistants Used
Developed in collaboration with **Antigravity** (Google DeepMind agentic coding assistant).
