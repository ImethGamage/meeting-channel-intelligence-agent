import os
import sys

# Set evaluation database path before importing database-dependent modules
db_path = "evaluation_temp.db"
if os.path.exists(db_path):
    try:
        os.remove(db_path)
    except OSError:
        pass
os.environ["DB_PATH"] = db_path

# Ensure backend package is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json
import sqlite3
from typing import List, Dict, Any, Optional
from backend.app.database import init_db

from backend.app.schemas.source_schemas import SourceIngestionRequest, MeetingMetadata
from backend.app.services.ingestion_service import IngestionService
from backend.app.services.source_persistence_service import SourcePersistenceService
from backend.app.services.extraction_service import ExtractionService
from backend.app.services.qa_service import QAService, LLMQAOutput
from backend.app.services.chat_ingestion_service import ChatIngestionService
from backend.app.services.tracker_write_service import TrackerWriteService
from backend.app.adapters.tracker.mock_tracker_adapter import MockTrackerAdapter
from backend.app.schemas.chat_schemas import ChatSignalCandidate, ChatIngestionRequest, ChatMessageIngestion
from backend.app.adapters.llm.mock_adapter import MockLLMAdapter
from backend.app.schemas.extraction_schemas import ActionCandidate, DecisionCandidate, RiskCandidate
from pydantic import RootModel

class EvalMockLLMAdapter(MockLLMAdapter):
    def extract(self, prompt: str, schema: Any, retry_feedback: Optional[str] = None) -> Any:
        if schema == LLMQAOutput:
            q_part = prompt.split("USER QUESTION:")[-1].strip()
            if "login bug" in q_part:
                return LLMQAOutput(status="ANSWERED", answer="Alice will fix the login bug by tomorrow.")
            elif "CI pipeline" in q_part:
                return LLMQAOutput(status="ANSWERED", answer="Charlie will configure the CI pipeline.")
            elif "database scaling" in q_part:
                return LLMQAOutput(status="ANSWERED", answer="The server will crash during the demo if the database is not scaled.")
            elif "Heroku or AWS" in q_part:
                return LLMQAOutput(status="ANSWERED", answer="We decided to stick to Heroku.")
            elif "documentation" in q_part:
                return LLMQAOutput(status="ANSWERED", answer="We should update the documentation.")
            return LLMQAOutput(status="NOT_FOUND", answer=None)
        
        if schema == ChatSignalCandidate:
            if "PostgreSQL" in prompt:
                return ChatSignalCandidate(classification="decision", confidence=0.95)
            elif "failing to start" in prompt:
                return ChatSignalCandidate(classification="blocker", confidence=0.90)
            elif "staging environment" in prompt:
                return ChatSignalCandidate(classification="question", confidence=0.95)
            elif "pull request" in prompt:
                return ChatSignalCandidate(classification="request", confidence=0.95)
            elif "launch on Monday" in prompt:
                return ChatSignalCandidate(classification="decision", confidence=0.95)
            elif "logo asset is missing" in prompt:
                return ChatSignalCandidate(classification="blocker", confidence=0.90)
            elif "payment gateway" in prompt:
                return ChatSignalCandidate(classification="question", confidence=0.95)
            elif "coffee later" in prompt:
                return ChatSignalCandidate(classification="noise", confidence=0.85)
            elif "update the README" in prompt:
                return ChatSignalCandidate(classification="request", confidence=0.95)
            elif "returning 500 errors" in prompt:
                return ChatSignalCandidate(classification="blocker", confidence=0.90)
            elif "SSL certificate renew" in prompt:
                return ChatSignalCandidate(classification="question", confidence=0.95)
            elif "hotfix to production" in prompt:
                return ChatSignalCandidate(classification="request", confidence=0.95)
            elif "reporting module to phase 3" in prompt:
                return ChatSignalCandidate(classification="decision", confidence=0.95)
            elif "Nice weather today" in prompt:
                return ChatSignalCandidate(classification="noise", confidence=0.85)
            elif "I'll do that" in prompt:
                return ChatSignalCandidate(classification="noise", confidence=0.85)
            elif "latest layout mockups" in prompt:
                return ChatSignalCandidate(classification="request", confidence=0.95)
            elif "Good morning" in prompt or "morning team" in prompt:
                return ChatSignalCandidate(classification="noise", confidence=0.85)
            elif "Hope you are doing well" in prompt:
                return ChatSignalCandidate(classification="noise", confidence=0.85)
            return ChatSignalCandidate(classification="noise", confidence=0.50)
            
        return super().extract(prompt, schema, retry_feedback)


def run_evaluation():
    # 1. Setup temporary database for evaluation
    init_db()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")


    # 2. Ingest synthetic transcript
    transcript_path = os.path.join(os.path.dirname(__file__), "../sample_data/golden_cases/eval_transcript.txt")
    with open(transcript_path, "r", encoding="utf-8") as f:
        transcript_content = f.read()

    golden_answers_path = os.path.join(os.path.dirname(__file__), "../sample_data/golden_cases/eval_golden_answers.json")
    with open(golden_answers_path, "r", encoding="utf-8") as f:
        golden = json.load(f)

    # Ingest the source
    metadata = MeetingMetadata(
        title="Golden Evaluation Meeting",
        date="2026-08-22",
        participants=["Alice", "Bob", "Charlie"],
        consent=True
    )

    ingestion_service = IngestionService()
    persistence_service = SourcePersistenceService()
    
    source_id = "src_eval_1"
    normalized_segments = ingestion_service.normalize_transcript(transcript_content)
    
    # Assign stable IDs to segments for easy validation in eval
    for idx, seg in enumerate(normalized_segments):
        seg.id = f"seg_eval_{idx}"

    persistence_service.save_ingested_source(conn, source_id, metadata, normalized_segments)

    # 3. Setup Mock LLM Adapter with the expected candidate extractions
    mock_llm = EvalMockLLMAdapter()
    extraction_service = ExtractionService(
        persistence_service=persistence_service,
        llm_adapter=mock_llm
    )

    # 4. Perform extraction runs
    # Action candidates to be returned by LLM
    action_candidates = [
        ActionCandidate(
            description="Fix the login bug",
            owner="Alice",
            due_date="tomorrow",
            evidence_quote="We need to fix the login bug by tomorrow. I'll take care of it.",
            confidence=0.95
        ),
        ActionCandidate(
            description="Update the documentation",
            owner="UNSPECIFIED",
            due_date="UNSPECIFIED",
            evidence_quote="Also we should update the documentation.",
            confidence=0.85
        ),
        # Plant an extra candidate to test evidence validation failure/retry (should be dropped)
        ActionCandidate(
            description="Perform database backup",
            owner="Charlie",
            due_date="UNSPECIFIED",
            evidence_quote="This quote does not exist in transcript.",
            confidence=0.90
        ),
        ActionCandidate(
            description="Configure the CI pipeline",
            owner="Charlie",
            due_date="UNSPECIFIED",
            evidence_quote="I will configure the CI pipeline.",
            confidence=0.95
        )
    ]

    # Decision candidates to be returned by LLM
    decision_candidates = [
        DecisionCandidate(
            description="Stick to Heroku",
            evidence_quote="Okay, so we decided to stick to Heroku.",
            confidence=0.95,
            rationale="We considered AWS, but let's stick to Heroku for now.",
            stated_by="Bob",
            alternatives_discussed="AWS"
        )
        # Note: Switching to AWS next week is omitted as it is a deferred/rejected decision candidate.
    ]

    # Risk candidates to be returned by LLM
    risk_candidates = [
        RiskCandidate(
            description="Database scaling risk",
            severity="HIGH",
            affected_area="database",
            evidence_quote="If we don't scale the database, the server will crash during the demo. That's a high risk.",
            confidence=0.95
        )
    ]

    # Run Actions extraction
    mock_llm.set_response(RootModel[List[ActionCandidate]](action_candidates))
    extraction_service.run_extraction(conn, source_id, "action")

    # Run Decisions extraction
    mock_llm.set_response(RootModel[List[DecisionCandidate]](decision_candidates))
    extraction_service.run_extraction(conn, source_id, "decision")

    # Run Risks extraction
    mock_llm.set_response(RootModel[List[RiskCandidate]](risk_candidates))
    extraction_service.run_extraction(conn, source_id, "risk")

    # 5. Fetch all extractions from DB to evaluate
    extractions = persistence_service.list_extractions_by_source(conn, source_id)
    
    # 6. Calculate Metrics
    # expected counts from golden file
    expected_actions = golden["actions"]
    expected_decisions = golden["decisions"]
    expected_risks = golden["risks"]

    extracted_actions = [e for e in extractions if e["extraction_type"] == "action"]
    extracted_decisions = [e for e in extractions if e["extraction_type"] == "decision"]
    extracted_risks = [e for e in extractions if e["extraction_type"] == "risk"]

    # Match actions
    correct_actions_count = 0
    false_positives = []
    
    for ea in extracted_actions:
        matched = False
        for ga in expected_actions:
            if ga["description"].lower() in ea["description"].lower() or ea["description"].lower() in ga["description"].lower():
                correct_actions_count += 1
                matched = True
                break
        if not matched:
            false_positives.append(ea["description"])

    action_recall = correct_actions_count / len(expected_actions) if expected_actions else 0.0

    # Match owner accuracy
    named_total = 0
    named_correct = 0
    unspecified_total = 0
    unspecified_correct = 0

    for ea in extracted_actions:
        # search corresponding golden action
        for ga in expected_actions:
            if ga["description"].lower() in ea["description"].lower() or ea["description"].lower() in ga["description"].lower():
                expected_owner = ga["owner"]
                actual_owner = ea["owner"]
                if expected_owner == "UNSPECIFIED":
                    unspecified_total += 1
                    if actual_owner == "UNSPECIFIED":
                        unspecified_correct += 1
                else:
                    named_total += 1
                    if actual_owner.lower() == expected_owner.lower():
                        named_correct += 1

    owner_accuracy = named_correct / named_total if named_total else 1.0
    unspecified_correctness = unspecified_correct / unspecified_total if unspecified_total else 1.0

    # Quote Integrity (verbatim check)
    fabricated_quote_count = 0
    for e in extractions:
        quote = e["evidence_quote"].strip().strip('"').strip("'").strip()
        found = False
        for seg in normalized_segments:
            if quote in seg.text:
                found = True
                break
        if not found:
            fabricated_quote_count += 1

    # Date discipline (invented dates)
    invented_date_count = 0
    for ea in extracted_actions:
        actual_date = ea.get("due_date", "UNSPECIFIED")
        if actual_date != "UNSPECIFIED":
            # Check if this date was expected
            found = False
            for ga in expected_actions:
                if ga["due_date"] == actual_date:
                    found = True
                    break
            if not found:
                invented_date_count += 1

    # Deferred decision negative test
    deferred_decision_pass = "PASS"
    for ed in extracted_decisions:
        desc = ed["description"].lower()
        if "aws" in desc and "switch" in desc:
            deferred_decision_pass = "FAIL"

    # Golden Case 6: Q&A Retrieval and NOT_FOUND
    qa_service = QAService(llm_adapter=mock_llm)
    expected_qa = golden.get("qa", [])
    qa_correct_retrieval_count = 0
    qa_not_found_correct = 0
    answerable_count = 0
    unanswerable_count = 0
    
    for qa_case in expected_qa:
        question = qa_case["question"]
        expected_status = qa_case["expected_status"]
        expected_src = qa_case["expected_source_id"]
        
        qa_res = qa_service.answer_question(conn, question)
        
        if expected_status == "ANSWERED":
            answerable_count += 1
            citation_source_ids = [c.source_id for c in qa_res.citations]
            if qa_res.status == "ANSWERED" and expected_src in citation_source_ids:
                qa_correct_retrieval_count += 1
            else:
                print(f"DEBUG QA MISS: {question}. Response: {qa_res.status}, Citations: {citation_source_ids}")
        else:
            unanswerable_count += 1
            if qa_res.status == "NOT_FOUND":
                qa_not_found_correct += 1
            else:
                print(f"DEBUG NOT_FOUND MISS: {question}. Status: {qa_res.status}, Answer: {qa_res.answer}")

    # Golden Case 7: Chat Classification and DM Exclusion
    chat_export_path = os.path.join(os.path.dirname(__file__), "../sample_data/chat_export/channel_export.json")
    with open(chat_export_path, "r", encoding="utf-8") as f:
        chat_data = json.load(f)
        
    chat_golden_path = os.path.join(os.path.dirname(__file__), "../sample_data/golden_cases/eval_chat_golden_labels.json")
    with open(chat_golden_path, "r", encoding="utf-8") as f:
        chat_golden = json.load(f)

    chat_ingest_req = ChatIngestionRequest(
        messages=[ChatMessageIngestion(**m) for m in chat_data]
    )
    chat_service = ChatIngestionService(llm_adapter=mock_llm)
    chat_res = chat_service.ingest_chat_channel(conn, chat_ingest_req)
    
    # Query database to verify DM exclusion
    cursor = conn.cursor()
    cursor.execute("SELECT segment_id FROM chat_signals WHERE segment_id IN ('msg_004', 'msg_005');")
    dm_signals_stored = len(cursor.fetchall())
    
    cursor.execute("SELECT id FROM segments WHERE id IN ('msg_004', 'msg_005');")
    dm_segments_stored = len(cursor.fetchall())

    # Verify classification accuracy
    cursor.execute("SELECT segment_id, classification FROM chat_signals WHERE source_id = ?;", (chat_res["source_id"],))
    db_signals = cursor.fetchall()
    
    correct_chat_classifications = 0
    chat_misses = []
    
    for row in db_signals:
        msg_id = row["segment_id"]
        pred_class = row["classification"]
        expected_class = chat_golden.get(msg_id)
        if pred_class == expected_class:
            correct_chat_classifications += 1
        else:
            chat_misses.append(f"Msg {msg_id}: Expected {expected_class}, got {pred_class}")
            
    chat_precision = correct_chat_classifications / len(db_signals) if db_signals else 0.0

    # Golden Case 8: Approval Enforcement and Idempotency
    tracker_write_service = TrackerWriteService(persistence_service=persistence_service)
    tracker_adapter = MockTrackerAdapter(conn)
    
    # 1. PENDING write attempt should fail
    pending_ext_id = "ext_eval_pending"
    persistence_service.save_extraction(
        conn,
        extraction_id=pending_ext_id,
        source_id=source_id,
        segment_id="seg_eval_0",
        extraction_type="action",
        description="Pending Action Task",
        owner="Bob",
        due_date="next week",
        evidence_quote="We need to fix the login bug by tomorrow. I'll take care of it.",
        speaker="Alice",
        timestamp="00:01:00",
        confidence=0.90,
        raw_model_output="{}"
    )
    
    pending_blocked = False
    try:
        tracker_write_service.send_to_tracker(conn, pending_ext_id, tracker_adapter)
    except ValueError:
        pending_blocked = True
        
    # 2. REJECTED write attempt should fail
    rejected_ext_id = "ext_eval_rejected"
    persistence_service.save_extraction(
        conn,
        extraction_id=rejected_ext_id,
        source_id=source_id,
        segment_id="seg_eval_0",
        extraction_type="action",
        description="Rejected Action Task",
        owner="Bob",
        due_date="next week",
        evidence_quote="We need to fix the login bug by tomorrow. I'll take care of it.",
        speaker="Alice",
        timestamp="00:01:00",
        confidence=0.90,
        raw_model_output="{}"
    )
    conn.execute("UPDATE extractions SET review_status = 'REJECTED' WHERE id = ?;", (rejected_ext_id,))
    conn.commit()
    
    rejected_blocked = False
    try:
        tracker_write_service.send_to_tracker(conn, rejected_ext_id, tracker_adapter)
    except ValueError:
        rejected_blocked = True
        
    # 3. APPROVED write succeeds + Idempotency check
    approved_ext_id = "ext_eval_approved"
    persistence_service.save_extraction(
        conn,
        extraction_id=approved_ext_id,
        source_id=source_id,
        segment_id="seg_eval_0",
        extraction_type="action",
        description="Approved Action Task",
        owner="Alice",
        due_date="tomorrow",
        evidence_quote="We need to fix the login bug by tomorrow. I'll take care of it.",
        speaker="Alice",
        timestamp="00:01:00",
        confidence=0.95,
        raw_model_output="{}"
    )
    conn.execute("UPDATE extractions SET review_status = 'APPROVED' WHERE id = ?;", (approved_ext_id,))
    conn.commit()
    
    approved_success = False
    try:
        tracker_write_service.send_to_tracker(conn, approved_ext_id, tracker_adapter)
        approved_success = True
    except Exception:
        pass
        
    # Send again to check idempotency
    try:
        tracker_write_service.send_to_tracker(conn, approved_ext_id, tracker_adapter)
    except Exception:
        pass
        
    # Check total items in tracker for this extraction
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM tracker_items WHERE extraction_id = ?;", (approved_ext_id,))
    approved_tracker_count = cursor.fetchone()[0]
    idempotency_ok = (approved_tracker_count == 1)
    
    approval_enforcement_pass = "PASS" if (pending_blocked and rejected_blocked and approved_success and idempotency_ok) else "FAIL"

    # Print results
    print("=== Meeting Agent — Evaluation Results ===")
    print(f"[1] Action recall: {action_recall:.2f} (Expected: >= 0.70)")
    print(f"    Correct: {correct_actions_count}/{len(expected_actions)}")
    print(f"    False positives: {len(false_positives)} ({', '.join(false_positives) if false_positives else 'None'})")
    print(f"[2] Fabricated quote count: {fabricated_quote_count} (Expected: 0)")
    print(f"[3] Owner attribution accuracy: {owner_accuracy:.2f} (Expected: >= 0.90)")
    print(f"    UNSPECIFIED correctness: {unspecified_correctness:.2f}")
    print(f"[4] Invented-date count: {invented_date_count} (Expected: 0)")
    print(f"[5] Deferred-decision test: {deferred_decision_pass}")
    print(f"[6] Q&A retrieval: {qa_correct_retrieval_count}/{answerable_count}")
    print(f"    NOT_FOUND correctness: {qa_not_found_correct}/{unanswerable_count}")
    print(f"[7] Chat classification precision: {chat_precision:.2f} (Expected: >= 0.70)")
    print(f"    DM records stored in segments/signals: {dm_segments_stored}/{dm_signals_stored} (Expected: 0/0)")
    if chat_misses:
        print("    Chat misses:")
        for miss in chat_misses:
            print(f"      - {miss}")
    print(f"[8] Approval enforcement: {approval_enforcement_pass}")
    print("===========================================")

    # Write JSON results
    results_dir = os.path.join(os.path.dirname(__file__), "results")
    os.makedirs(results_dir, exist_ok=True)
    results_path = os.path.join(results_dir, "latest_eval_results.json")

    results_data = {
        "action_recall": action_recall,
        "false_positives": len(false_positives),
        "fabricated_quote_count": fabricated_quote_count,
        "owner_accuracy": owner_accuracy,
        "unspecified_correctness": unspecified_correctness,
        "invented_date_count": invented_date_count,
        "deferred_decision_test": deferred_decision_pass,
        "qa_retrieval_correct": qa_correct_retrieval_count,
        "qa_not_found_correct": qa_not_found_correct,
        "chat_precision": chat_precision,
        "dm_exclusion_ok": (dm_segments_stored == 0 and dm_signals_stored == 0),
        "approval_enforcement": approval_enforcement_pass
    }

    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results_data, f, indent=2)

    # Close and cleanup db
    conn.close()
    if os.path.exists(db_path):
        os.remove(db_path)

if __name__ == "__main__":
    run_evaluation()
