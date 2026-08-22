import sqlite3
from datetime import datetime, UTC
from typing import Optional, Dict, Any
from backend.app.services.source_persistence_service import SourcePersistenceService

class ReviewService:
    def __init__(self, persistence_service: Optional[SourcePersistenceService] = None):
        self.persistence_service = persistence_service or SourcePersistenceService()

    def approve(self, db: sqlite3.Connection, extraction_id: str, reviewer: str) -> None:
        """
        Approves a PENDING extraction.
        """
        extraction = self.persistence_service.get_extraction(db, extraction_id)
        if not extraction:
            raise ValueError(f"Extraction {extraction_id} not found.")

        if extraction["review_status"] != "PENDING":
            raise ValueError(f"Cannot approve extraction from state {extraction['review_status']}. Only PENDING extractions can be approved.")

        reviewed_at = datetime.now(UTC).isoformat()
        self.persistence_service.update_extraction_review(
            db,
            extraction_id=extraction_id,
            review_status="APPROVED",
            reviewer=reviewer,
            reviewed_at=reviewed_at
        )

        # Log audit event
        db.execute(
            """
            INSERT INTO audit_logs (event_type, source_id, extraction_id, detail, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                "extraction_approved",
                extraction["source_id"],
                extraction_id,
                f"Extraction approved by {reviewer}.",
                reviewed_at
            )
        )
        db.commit()

    def edit_and_approve(
        self,
        db: sqlite3.Connection,
        extraction_id: str,
        reviewer: str,
        description: str,
        owner: Optional[str] = None,
        due_date: Optional[str] = None,
        extra_fields: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Edits fields and approves the extraction. Preserves original raw_model_output.
        """
        extraction = self.persistence_service.get_extraction(db, extraction_id)
        if not extraction:
            raise ValueError(f"Extraction {extraction_id} not found.")

        if extraction["review_status"] != "PENDING":
            raise ValueError(f"Cannot edit and approve extraction from state {extraction['review_status']}. Only PENDING extractions can be modified.")

        reviewed_at = datetime.now(UTC).isoformat()
        
        # Serialize extra fields if provided
        import json
        extra_fields_json = json.dumps(extra_fields) if extra_fields is not None else None

        self.persistence_service.update_extraction_review(
            db,
            extraction_id=extraction_id,
            review_status="APPROVED",
            reviewer=reviewer,
            reviewed_at=reviewed_at,
            description=description,
            owner=owner,
            due_date=due_date,
            extra_fields=extra_fields_json
        )

        # Log audit event
        db.execute(
            """
            INSERT INTO audit_logs (event_type, source_id, extraction_id, detail, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                "extraction_edited_and_approved",
                extraction["source_id"],
                extraction_id,
                f"Extraction edited and approved by {reviewer}.",
                reviewed_at
            )
        )
        db.commit()

    def reject(self, db: sqlite3.Connection, extraction_id: str, reviewer: str, reason: Optional[str] = None) -> None:
        """
        Rejects a PENDING extraction.
        """
        extraction = self.persistence_service.get_extraction(db, extraction_id)
        if not extraction:
            raise ValueError(f"Extraction {extraction_id} not found.")

        if extraction["review_status"] != "PENDING":
            raise ValueError(f"Cannot reject extraction from state {extraction['review_status']}. Only PENDING extractions can be rejected.")

        reviewed_at = datetime.now(UTC).isoformat()
        self.persistence_service.update_extraction_review(
            db,
            extraction_id=extraction_id,
            review_status="REJECTED",
            reviewer=reviewer,
            reviewed_at=reviewed_at
        )

        # Log audit event with rejection reason if present
        detail = f"Extraction rejected by {reviewer}."
        if reason:
            detail += f" Reason: {reason}"

        db.execute(
            """
            INSERT INTO audit_logs (event_type, source_id, extraction_id, detail, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                "extraction_rejected",
                extraction["source_id"],
                extraction_id,
                detail,
                reviewed_at
            )
        )
        db.commit()
