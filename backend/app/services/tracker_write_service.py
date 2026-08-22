import sqlite3
from datetime import datetime, UTC
from typing import Optional, Dict, Any
from backend.app.adapters.tracker.base import TrackerAdapter
from backend.app.adapters.tracker.mock_tracker_adapter import MockTrackerAdapter
from backend.app.services.source_persistence_service import SourcePersistenceService

class TrackerWriteService:
    def __init__(
        self,
        persistence_service: Optional[SourcePersistenceService] = None,
        tracker_adapter: Optional[TrackerAdapter] = None
    ):
        self.persistence_service = persistence_service or SourcePersistenceService()
        self.tracker_adapter = tracker_adapter

    def send_to_tracker(
        self,
        db: sqlite3.Connection,
        extraction_id: str,
        adapter: Optional[TrackerAdapter] = None
    ) -> Dict[str, Any]:
        """
        Sends an approved action extraction to the tracker.
        Enforces review status check and extraction type verification.
        Logs all attempts (succeeded, deduplicated, blocked) in the audit logs.
        """
        extraction = self.persistence_service.get_extraction(db, extraction_id)
        if not extraction:
            raise ValueError(f"Extraction {extraction_id} not found.")

        # Resolve adapter
        active_adapter = adapter or self.tracker_adapter or MockTrackerAdapter(db)

        # Enforce approval status
        if extraction["review_status"] != "APPROVED":
            created_at = datetime.now(UTC).isoformat()
            db.execute(
                """
                INSERT INTO audit_logs (event_type, source_id, extraction_id, detail, created_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (
                    "tracker_write_blocked",
                    extraction["source_id"],
                    extraction_id,
                    f"Blocked send to tracker: extraction status is '{extraction['review_status']}'. Must be APPROVED.",
                    created_at
                )
            )
            db.commit()
            raise ValueError(f"Cannot send extraction {extraction_id} to tracker. Status is '{extraction['review_status']}'.")

        # Enforce that only action extractions are sent to tracker
        if extraction["extraction_type"] != "action":
            created_at = datetime.now(UTC).isoformat()
            db.execute(
                """
                INSERT INTO audit_logs (event_type, source_id, extraction_id, detail, created_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (
                    "tracker_write_blocked",
                    extraction["source_id"],
                    extraction_id,
                    f"Blocked send to tracker: extraction type is '{extraction['extraction_type']}'. Only 'action' is allowed.",
                    created_at
                )
            )
            db.commit()
            raise ValueError(f"Only action extractions can be sent to the task tracker. Got '{extraction['extraction_type']}'.")

        # Check if it already exists in the tracker to log deduplication properly
        cursor = db.cursor()
        cursor.execute("SELECT id FROM tracker_items WHERE extraction_id = ?;", (extraction_id,))
        already_exists = cursor.fetchone() is not None

        # Build payload
        payload = {
            "description": extraction["description"],
            "owner": extraction.get("owner") or "UNSPECIFIED",
            "due_date": extraction.get("due_date") or "UNSPECIFIED",
            "evidence_quote": extraction["evidence_quote"],
            "source_id": extraction["source_id"],
            "timestamp": extraction.get("timestamp")
        }

        # Perform the write using the adapter
        result = active_adapter.create_item(extraction_id, payload)

        created_at = datetime.now(UTC).isoformat()
        if already_exists:
            event_type = "tracker_write_deduplicated"
            detail = f"Deduplicated tracker write attempt for extraction {extraction_id}."
        else:
            event_type = "tracker_write_succeeded"
            detail = f"Successfully created tracker item for extraction {extraction_id}."

        db.execute(
            """
            INSERT INTO audit_logs (event_type, source_id, extraction_id, detail, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                event_type,
                extraction["source_id"],
                extraction_id,
                detail,
                created_at
            )
        )
        db.commit()

        return result
