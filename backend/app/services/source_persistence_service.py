import json
import sqlite3
from datetime import datetime, UTC
from typing import List, Optional
from backend.app.schemas.source_schemas import MeetingMetadata, Segment, StoredSourceSummary, StoredSourceResponse

class SourcePersistenceService:
    """Service to handle SQLite operations for sources, segments, and audit logs."""

    def save_ingested_source(
        self,
        conn: sqlite3.Connection,
        source_id: str,
        metadata: MeetingMetadata,
        segments: List[Segment]
    ) -> None:
        """
        Saves a successfully ingested source and all its segments inside a transaction.
        Also records an audit log event.
        """
        created_at = datetime.now(UTC).isoformat()
        participants_json = json.dumps(metadata.participants)

        try:
            # We explicitly begin transaction here if not already handled
            conn.execute("BEGIN TRANSACTION;")

            # Insert source
            conn.execute(
                """
                INSERT INTO sources (id, type, title, date, participants, consent, status, refusal_reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    source_id,
                    "meeting",
                    metadata.title,
                    metadata.date,
                    participants_json,
                    1 if metadata.consent else 0,
                    "ingested",
                    None,
                    created_at
                )
            )

            # Insert segments
            for segment in segments:
                conn.execute(
                    """
                    INSERT INTO segments (id, source_id, speaker, timestamp, text, order_index)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        segment.id,
                        source_id,
                        segment.speaker,
                        segment.timestamp,
                        segment.text,
                        segment.order_index
                    )
                )

            # Record audit log
            conn.execute(
                """
                INSERT INTO audit_logs (event_type, source_id, detail, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (
                    "source_ingestion",
                    source_id,
                    f"Successfully ingested source: '{metadata.title}' with {len(segments)} segments.",
                    created_at
                )
            )

            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e

    def save_refused_source(
        self,
        conn: sqlite3.Connection,
        source_id: str,
        metadata: MeetingMetadata,
        refusal_reason: str
    ) -> None:
        """
        Saves a minimal refusal source record without transcript contents or segments inside a transaction.
        Also records an audit log event.
        """
        created_at = datetime.now(UTC).isoformat()
        # Ensure we store basic metadata if safe, but do not touch transcript segments.
        participants_json = json.dumps(metadata.participants)

        try:
            conn.execute("BEGIN TRANSACTION;")

            conn.execute(
                """
                INSERT INTO sources (id, type, title, date, participants, consent, status, refusal_reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    source_id,
                    "meeting",
                    metadata.title,
                    metadata.date,
                    participants_json,
                    1 if metadata.consent else 0,
                    "refused",
                    refusal_reason,
                    created_at
                )
            )

            conn.execute(
                """
                INSERT INTO audit_logs (event_type, source_id, detail, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (
                    "consent_refusal",
                    source_id,
                    f"Refused ingestion for source: '{metadata.title}'. Reason: {refusal_reason}",
                    created_at
                )
            )

            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e

    def list_sources(self, conn: sqlite3.Connection) -> List[StoredSourceSummary]:
        """
        Retrieves all stored sources from the database.
        """
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, type, title, date, participants, consent, status, created_at
            FROM sources
            ORDER BY created_at DESC;
            """
        )
        rows = cursor.fetchall()
        
        summaries = []
        for row in rows:
            summaries.append(
                StoredSourceSummary(
                    id=row["id"],
                    type=row["type"],
                    title=row["title"],
                    date=row["date"],
                    participants=json.loads(row["participants"]),
                    consent=bool(row["consent"]),
                    status=row["status"],
                    created_at=row["created_at"]
                )
            )
        return summaries

    def get_source(self, conn: sqlite3.Connection, source_id: str) -> Optional[StoredSourceResponse]:
        """
        Retrieves details of a single source along with its ordered segments.
        """
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, type, title, date, participants, consent, status, refusal_reason, created_at
            FROM sources
            WHERE id = ?;
            """,
            (source_id,)
        )
        source_row = cursor.fetchone()
        if not source_row:
            return None

        cursor.execute(
            """
            SELECT id, speaker, timestamp, text, order_index
            FROM segments
            WHERE source_id = ?
            ORDER BY order_index ASC;
            """,
            (source_id,)
        )
        segment_rows = cursor.fetchall()

        segments = [
            Segment(
                id=row["id"],
                speaker=row["speaker"],
                timestamp=row["timestamp"],
                text=row["text"],
                order_index=row["order_index"]
            )
            for row in segment_rows
        ]

        return StoredSourceResponse(
            id=source_row["id"],
            type=source_row["type"],
            title=source_row["title"],
            date=source_row["date"],
            participants=json.loads(source_row["participants"]),
            consent=bool(source_row["consent"]),
            status=source_row["status"],
            refusal_reason=source_row["refusal_reason"],
            created_at=source_row["created_at"],
            segments=segments
        )
