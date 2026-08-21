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

        conn.commit()
    finally:
        conn.close()
