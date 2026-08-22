import os
import uuid
import json
import sqlite3
from datetime import datetime, UTC
from typing import List, Optional, Dict, Any, Type
from pydantic import BaseModel

from backend.app.schemas.source_schemas import StoredSourceResponse, Segment
from backend.app.schemas.extraction_schemas import ActionCandidate, DecisionCandidate, RiskCandidate
from backend.app.adapters.llm.base import LLMAdapter
from backend.app.adapters.llm.factory import get_llm_adapter
from backend.app.services.consent_service import ConsentService, ConsentRefusedError
from backend.app.services.evidence_validator import EvidenceValidator
from backend.app.services.source_persistence_service import SourcePersistenceService

PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

class ExtractionService:
    def __init__(
        self,
        persistence_service: Optional[SourcePersistenceService] = None,
        consent_service: Optional[ConsentService] = None,
        llm_adapter: Optional[LLMAdapter] = None
    ):
        self.persistence_service = persistence_service or SourcePersistenceService()
        self.consent_service = consent_service or ConsentService()
        self.llm_adapter = llm_adapter or get_llm_adapter()

    def _load_prompt(self, filename: str) -> str:
        path = os.path.join(PROMPTS_DIR, filename)
        if not os.path.exists(path):
            raise FileNotFoundError(f"Prompt template file not found at: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def run_extraction(
        self,
        db: sqlite3.Connection,
        source_id: str,
        extraction_type: str
    ) -> List[Dict[str, Any]]:
        """
        Loads the source, verifies consent, runs the LLM extraction, validates evidence,
        handles retries for invalid evidence quotes, and saves PENDING extractions.
        """
        # 1. Load source
        source: Optional[StoredSourceResponse] = self.persistence_service.get_source(db, source_id)
        if not source:
            raise ValueError(f"Source with ID {source_id} not found.")

        # 2. Enforce Consent Gate
        # consent must be true, otherwise verify_consent raises ConsentRefusedError
        metadata = source  # metadata fields exist on StoredSourceResponse
        self.consent_service.verify_consent(metadata)

        # 3. Choose Prompt template and Schema based on type
        if extraction_type == "action":
            prompt_file = "extract_actions.txt"
            schema = ActionCandidate
        elif extraction_type == "decision":
            prompt_file = "extract_decisions.txt"
            schema = DecisionCandidate
        elif extraction_type == "risk":
            prompt_file = "extract_risks.txt"
            schema = RiskCandidate
        else:
            raise ValueError(f"Unsupported extraction type: {extraction_type}")

        prompt_template = self._load_prompt(prompt_file)

        # 4. Format transcript
        formatted_segments = []
        for seg in source.segments:
            formatted_segments.append(f"{seg.timestamp} {seg.speaker}: {seg.text}")
        transcript_text = "\n".join(formatted_segments)

        prompt = prompt_template.format(transcript_text=transcript_text)

        # 5. Call LLM
        # We expect a JSON list of candidate objects from LLM.
        # To handle general prompt schema validation, we call LLMAdapter.extract with a wrapper
        # or we parse a custom list model. Let's define a dynamic model to parse list of schema:
        from pydantic import RootModel
        ListModel = RootModel[List[schema]]  # type: ignore

        try:
            parsed_list = self.llm_adapter.extract(prompt, ListModel)
            candidates = parsed_list.root
        except Exception as e:
            # Audit log LLM failure
            created_at = datetime.now(UTC).isoformat()
            db.execute(
                """
                INSERT INTO audit_logs (event_type, source_id, detail, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (
                    "extraction_llm_failure",
                    source_id,
                    f"LLM extraction failed for type {extraction_type}. Error: {str(e)}",
                    created_at
                )
            )
            db.commit()
            raise RuntimeError(f"LLM call or JSON parsing failed: {str(e)}") from e

        saved_extractions = []

        # 6. Process each candidate
        for candidate in candidates:
            # Check evidence quote
            is_valid, matched_seg = EvidenceValidator.validate_quote(candidate.evidence_quote, source.segments)

            # If not valid, perform a single retry
            if not is_valid:
                retry_feedback = (
                    f"The evidence quote '{candidate.evidence_quote}' was not found verbatim. "
                    "Return an exact quote from the provided transcript."
                )
                try:
                    # Retry with the feedback
                    corrected_candidate = self.llm_adapter.extract(prompt, schema, retry_feedback=retry_feedback)
                    is_valid, matched_seg = EvidenceValidator.validate_quote(corrected_candidate.evidence_quote, source.segments)
                    if is_valid:
                        candidate = corrected_candidate
                except Exception:
                    # Retry failed or errored out, we drop it
                    is_valid = False

            # If still invalid after retry, drop it and record audit log
            if not is_valid:
                created_at = datetime.now(UTC).isoformat()
                db.execute(
                    """
                    INSERT INTO audit_logs (event_type, source_id, detail, created_at)
                    VALUES (?, ?, ?, ?);
                    """,
                    (
                        "extraction_evidence_failure",
                        source_id,
                        f"Dropped {extraction_type} candidate. Quote not found verbatim: '{candidate.evidence_quote}'",
                        created_at
                    )
                )
                db.commit()
                continue

            # 7. Save valid candidate as PENDING
            extraction_id = f"ext_{uuid.uuid4()}"
            
            # Prepare type-specific fields
            description = candidate.description
            confidence = candidate.confidence
            evidence_quote = candidate.evidence_quote
            raw_model_output = json.dumps(candidate.model_dump())

            # Real segment metadata
            segment_id = matched_seg.id if matched_seg else None
            speaker = matched_seg.speaker if matched_seg else None
            timestamp = matched_seg.timestamp if matched_seg else None

            # Action fields
            owner = getattr(candidate, "owner", "UNSPECIFIED")
            due_date = getattr(candidate, "due_date", "UNSPECIFIED")

            # Decision or Risk extra fields
            extra_fields_dict = {}
            if extraction_type == "decision":
                extra_fields_dict = {
                    "rationale": getattr(candidate, "rationale", "UNSPECIFIED"),
                    "stated_by": getattr(candidate, "stated_by", "UNSPECIFIED"),
                    "alternatives_discussed": getattr(candidate, "alternatives_discussed", "UNSPECIFIED")
                }
            elif extraction_type == "risk":
                extra_fields_dict = {
                    "severity": getattr(candidate, "severity", "UNSPECIFIED"),
                    "affected_area": getattr(candidate, "affected_area", "UNSPECIFIED")
                }
            
            extra_fields_json = json.dumps(extra_fields_dict) if extra_fields_dict else None

            self.persistence_service.save_extraction(
                db,
                extraction_id=extraction_id,
                source_id=source_id,
                segment_id=segment_id,
                extraction_type=extraction_type,
                description=description,
                owner=owner,
                due_date=due_date,
                evidence_quote=evidence_quote,
                speaker=speaker,
                timestamp=timestamp,
                confidence=confidence,
                raw_model_output=raw_model_output,
                extra_fields=extra_fields_json
            )

            saved_extractions.append({
                "id": extraction_id,
                "extraction_type": extraction_type,
                "description": description,
                "review_status": "PENDING"
            })

        return saved_extractions
