import os
import uuid
import sqlite3
import json
from datetime import datetime, UTC
from typing import Optional, List, Dict, Any

from backend.app.schemas.chat_schemas import ChatIngestionRequest, ChatSignalCandidate
from backend.app.adapters.llm.base import LLMAdapter
from backend.app.adapters.llm.factory import get_llm_adapter

PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

class ChatIngestionService:
    def __init__(self, llm_adapter: Optional[LLMAdapter] = None):
        self.llm_adapter = llm_adapter or get_llm_adapter()

    def _load_prompt(self) -> str:
        path = os.path.join(PROMPTS_DIR, "classify_chat_signal.txt")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Classify prompt not found at: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def ingest_chat_channel(
        self,
        db: sqlite3.Connection,
        payload: ChatIngestionRequest
    ) -> Dict[str, Any]:
        """
        Ingests chat export, filters out DMs, saves segments, runs classification,
        and stores signals in chat_signals table.
        """
        source_id = f"src_chat_{uuid.uuid4()}"
        created_at = datetime.now(UTC).isoformat()
        today = datetime.now(UTC).date().isoformat()

        # Collect unique authors as participants
        authors = list(set(msg.author for msg in payload.messages if not msg.is_dm))
        authors_json = json.dumps(authors)

        # 1. Save source metadata
        db.execute(
            """
            INSERT INTO sources (id, type, title, date, participants, consent, status, refusal_reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                source_id,
                "chat_channel",
                "Chat channel export",
                today,
                authors_json,
                1,  # consent always True for chat uploads
                "ingested",
                None,
                created_at
            )
        )

        prompt_template = self._load_prompt()
        skipped_dms = 0
        ingested_count = 0
        signals_created = []

        # 2. Iterate and process each message
        for idx, msg in enumerate(payload.messages):
            if msg.is_dm:
                skipped_dms += 1
                continue  # DM EXCLUSION: do not store, do not classify

            # Save chat message in segments table
            segment_id = msg.message_id or f"msg_{uuid.uuid4()}"
            db.execute(
                """
                INSERT INTO segments (id, source_id, speaker, timestamp, text, order_index)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    segment_id,
                    source_id,
                    msg.author,
                    msg.timestamp,
                    msg.text,
                    idx
                )
            )

            # Index message in segments_fts table
            db.execute(
                """
                INSERT INTO segments_fts (text, source_id, segment_id, speaker, timestamp)
                VALUES (?, ?, ?, ?, ?);
                """,
                (
                    msg.text,
                    source_id,
                    segment_id,
                    msg.author,
                    msg.timestamp
                )
            )

            # 3. Classify signal using LLM adapter
            prompt = prompt_template.format(text=msg.text)
            try:
                classification_result = self.llm_adapter.extract(prompt, ChatSignalCandidate)
                classification = classification_result.classification
                confidence = classification_result.confidence
            except Exception:
                # Fallback to noise if classification fails
                classification = "noise"
                confidence = 0.5

            # 4. Save signal in chat_signals table
            signal_id = f"sig_{uuid.uuid4()}"
            db.execute(
                """
                INSERT INTO chat_signals (id, source_id, segment_id, channel, author, classification, confidence, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    signal_id,
                    source_id,
                    segment_id,
                    msg.channel,
                    msg.author,
                    classification,
                    confidence,
                    created_at
                )
            )

            ingested_count += 1
            signals_created.append({
                "message_id": segment_id,
                "classification": classification,
                "confidence": confidence
            })

        db.commit()

        return {
            "source_id": source_id,
            "ingested_count": ingested_count,
            "skipped_dms": skipped_dms,
            "signals": signals_created
        }
