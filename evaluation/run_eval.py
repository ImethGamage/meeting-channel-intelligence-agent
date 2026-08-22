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
from typing import List, Dict, Any
from backend.app.database import init_db

from backend.app.schemas.source_schemas import SourceIngestionRequest, MeetingMetadata
from backend.app.services.ingestion_service import IngestionService
from backend.app.services.source_persistence_service import SourcePersistenceService
from backend.app.services.extraction_service import ExtractionService
from backend.app.adapters.llm.mock_adapter import MockLLMAdapter
from backend.app.schemas.extraction_schemas import ActionCandidate, DecisionCandidate, RiskCandidate
from pydantic import RootModel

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
    mock_llm = MockLLMAdapter()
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
        "deferred_decision_test": deferred_decision_pass
    }

    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results_data, f, indent=2)

    # Close and cleanup db
    conn.close()
    if os.path.exists(db_path):
        os.remove(db_path)

if __name__ == "__main__":
    run_evaluation()
