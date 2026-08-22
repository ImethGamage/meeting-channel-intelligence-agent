import sqlite3
import os
from typing import Generator

DB_PATH = os.environ.get("DB_PATH", "meeting_agent.db")

def get_db_connection() -> sqlite3.Connection:
    """
    Creates and returns a short-lived SQLite database connection.
    Enforces foreign key support.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    # Return row objects which allow accessing columns by name
    conn.row_factory = sqlite3.Row
    return conn

def get_db() -> Generator[sqlite3.Connection, None, None]:
    """
    FastAPI dependency that yields a database connection and closes it afterwards.
    """
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()

def init_db() -> None:
    """
    Initializes the database by creating all required tables if they do not exist.
    """
    conn = get_db_connection()
    try:
        # Create sources table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                date TEXT NOT NULL,
                participants TEXT NOT NULL,
                consent INTEGER NOT NULL,
                status TEXT NOT NULL,
                refusal_reason TEXT NULL,
                created_at TEXT NOT NULL
            );
        """)

        # Create segments table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS segments (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                speaker TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                text TEXT NOT NULL,
                order_index INTEGER NOT NULL,
                FOREIGN KEY(source_id) REFERENCES sources(id)
            );
        """)

        # Create extractions table (planned for later phases, kept empty now)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS extractions (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                segment_id TEXT NULL,
                extraction_type TEXT,
                description TEXT,
                owner TEXT,
                due_date TEXT,
                evidence_quote TEXT,
                speaker TEXT,
                timestamp TEXT,
                confidence REAL,
                extra_fields TEXT,
                raw_model_output TEXT,
                review_status TEXT,
                reviewer TEXT,
                reviewed_at TEXT,
                FOREIGN KEY(source_id) REFERENCES sources(id)
            );
        """)

        # Create tracker_items table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tracker_items (
                id TEXT PRIMARY KEY,
                extraction_id TEXT UNIQUE,
                payload TEXT,
                created_at TEXT,
                FOREIGN KEY(extraction_id) REFERENCES extractions(id)
            );
        """)

        # Create audit_logs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                extraction_id TEXT NULL,
                source_id TEXT NULL,
                detail TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(source_id) REFERENCES sources(id)
            );
        """)

        # Create segments_fts FTS5 virtual table
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS segments_fts USING fts5(
                text,
                source_id UNINDEXED,
                segment_id UNINDEXED,
                speaker UNINDEXED,
                timestamp UNINDEXED
            );
        """)

        # Create chat_signals table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_signals (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                segment_id TEXT NOT NULL,
                channel TEXT,
                author TEXT,
                classification TEXT,
                confidence REAL,
                created_at TEXT,
                FOREIGN KEY(source_id) REFERENCES sources(id),
                FOREIGN KEY(segment_id) REFERENCES segments(id)
            );
        """)

        # Create digests table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS digests (
                id TEXT PRIMARY KEY,
                channel_or_scope TEXT,
                date TEXT,
                content TEXT,
                created_at TEXT
            );
        """)

        # Sync existing segments into FTS5 virtual table
        conn.execute("""
            INSERT INTO segments_fts(text, source_id, segment_id, speaker, timestamp)
            SELECT text, source_id, id, speaker, timestamp FROM segments
            WHERE id NOT IN (SELECT segment_id FROM segments_fts);
        """)

        conn.commit()
    finally:
        conn.close()
