# Demo Preparation Checklist

This guide outlines a step-by-step walkthrough script for demonstrating the project capabilities during an interview.

---

## 1. Project Overview & Architecture (30 Seconds)
- **Goal Statement**: *"This application processes unstructured meeting transcripts and Slack chat channels into structured, trustworthy action items, decisions, and risks."*
- **Aesthetic check**: Show the dark-mode React interface. Point out the core navigation (Sources, Review, Tracker, Q&A, Utilities).
- **Core Principle**: Explain the emphasis on trustworthiness (backend consent gate, verbatim evidence validation, human review before task tracker commits).

---

## 2. Step-by-Step Demonstration Flow

### Step A: Source Ingest & Validation (1.5 Minutes)
1. Go to the **Sources / Ingestion** tab.
2. Ingest a transcript where **consent is checked**:
   - **Title**: *"Sprint Planning"*
   - **Date**: *"2026-08-23"*
   - **Participants**: *"Alice, Bob"*
   - **Consent**: Checked.
   - **Transcript**: Copy and paste:
     ```
     [00:01:00] Alice: I will fix the login bug by tomorrow.
     [00:02:00] Bob: Let's stick to using SQLite for persistence.
     ```
3. Click **Ingest Transcript**. Show that the meeting appears in the table with status `ingested`.
4. Now, demonstrate the **Consent Gate**:
   - Fill in a new form, but **uncheck** the Consent box.
   - Click **Ingest**. Note the system returns a `403 Forbidden` error (or displays the consent refusal message) and blocks further processing.

### Step B: Extraction & Grounding (2 Minutes)
1. In the **Sources** list, click on the **Sprint Planning** meeting we just ingested.
2. The split-screen opens. On the left, see the normalized transcript segment rows.
3. On the right, click **+ Action** to trigger LLM extraction.
4. Show that the action finding appears: *"Fix the login bug"*.
5. Point out the metadata: Owner is `Alice`, Due Date is `tomorrow`.
6. **Highlighting grounding**: Click on the action card. Show that the transcript segment containing the evidence quote (*"I will fix the login bug by tomorrow"* ) is visually highlighted in blue.

### Step C: Human Review & Tracker (2 Minutes)
1. Switch to the **Review Queue** tab.
2. Locate the pending extractions.
3. Show the **Approve** action:
   - Click **Approve**. Explain that the backend moves the extraction status from `PENDING` to `APPROVED` and automatically dispatches it to the Task Tracker adapter.
4. Show the **Edit + Approve** action:
   - For another extraction, click **Edit**.
   - Modify the owner from `UNSPECIFIED` to `Charlie`.
   - Click **Save & Approve**.
5. Switch to the **Mock Tracker** tab.
6. Verify that the approved tasks are listed. Explain the **Idempotency Safeguard**: *"If we attempt to send the same approved action ID twice, the MockTrackerAdapter blocks duplicate writes and returns the existing item safely."*
7. Mention that if we try to bypass the UI and `POST` a pending or rejected action to `/tracker/send/{id}`, the backend throws a `400 Bad Request` block.

### Step D: Cross-source Q&A Retrieval (1.5 Minutes)
1. Switch to the **Q&A Retrieval** tab.
2. Ask an **answerable question**: *"Who is fixing the login bug?"*
3. Click **Ask Question**. Show the answer alongside the citation (Speaker: Alice, Timestamp, Source).
4. Ask an **unanswerable question**: *"What is our budget for next year?"*
5. Click **Ask**. Note the response reads: *"Not found in the available sources."* (no LLM hallucination).

### Step E: Chat & Digests (1.5 Minutes)
1. Go to the **Utilities** tab.
2. Ingest a sample Slack export (e.g. upload `/sample_data/chat_export/channel_export.json` or paste it). Show it identifies and filters out DMs, classifying channel messages into `decision`, `blocker`, `question`, `request`, or `noise`.
3. In the Digest section, click **Trigger Scheduled Digest**. Show the output containing cited summaries of approved actions and channel decisions.

---

## 3. Post-Demo Closing Statements
- **Strongest part**: The end-to-end human-in-the-loop lifecycle backed by programmatic database verification (CORS, FTS5 speed, and verbatim match verification).
- **Next steps with another week**: Integrate OAuth 2.0 multi-tenant authentication, and construct real connector adapters for Jira and Slack APIs using the developed abstract classes.
