import sqlite3
import json
import uuid
from datetime import datetime, UTC
from typing import Dict, Any, List
from backend.app.adapters.tracker.base import TrackerAdapter

class MockTrackerAdapter(TrackerAdapter):
    def __init__(self, db_conn: sqlite3.Connection):
        self.conn = db_conn

    def create_item(self, extraction_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Creates a mock tracker item in the database.
        Enforces idempotency using the unique extraction_id constraint.
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM tracker_items WHERE extraction_id = ?;", (extraction_id,))
        row = cursor.fetchone()
        if row:
            # Idempotent response: return existing record
            return {
                "id": row["id"],
                "extraction_id": row["extraction_id"],
                "payload": json.loads(row["payload"]),
                "created_at": row["created_at"]
            }

        item_id = f"trk_{uuid.uuid4()}"
        created_at = datetime.now(UTC).isoformat()
        payload_str = json.dumps(payload)

        try:
            self.conn.execute(
                """
                INSERT INTO tracker_items (id, extraction_id, payload, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (item_id, extraction_id, payload_str, created_at)
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            # Handle duplicate key if hit concurrently
            cursor.execute("SELECT * FROM tracker_items WHERE extraction_id = ?;", (extraction_id,))
            row = cursor.fetchone()
            if row:
                return {
                    "id": row["id"],
                    "extraction_id": row["extraction_id"],
                    "payload": json.loads(row["payload"]),
                    "created_at": row["created_at"]
                }
            raise

        return {
            "id": item_id,
            "extraction_id": extraction_id,
            "payload": payload,
            "created_at": created_at
        }

    def list_items(self) -> List[Dict[str, Any]]:
        """
        Lists all mock tracker items.
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM tracker_items ORDER BY created_at DESC;")
        rows = cursor.fetchall()
        items = []
        for row in rows:
            items.append({
                "id": row["id"],
                "extraction_id": row["extraction_id"],
                "payload": json.loads(row["payload"]),
                "created_at": row["created_at"]
            })
        return items
