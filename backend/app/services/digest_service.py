import os
import sqlite3
import json
import uuid
import re
from datetime import datetime, UTC
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from backend.app.adapters.llm.base import LLMAdapter
from backend.app.adapters.llm.factory import get_llm_adapter

PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

class LLMDigestOutput(BaseModel):
    things_that_moved: List[str]
    needs_attention: List[str]
    to_decide: List[str]

class DigestService:
    def __init__(self, llm_adapter: Optional[LLMAdapter] = None):
        self.llm_adapter = llm_adapter or get_llm_adapter()

    def _load_prompt(self) -> str:
        path = os.path.join(PROMPTS_DIR, "generate_digest.txt")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Digest prompt template not found at: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def generate_daily_digest(self, db: sqlite3.Connection, for_date: str) -> Dict[str, Any]:
        """
        Gathers approved extractions and chat signals for for_date, generates digest,
        enriches citations from DB rows, persists, and returns the result.
        """
        # 1. Fetch approved extractions for target date
        cursor = db.cursor()
        cursor.execute(
            """
            SELECT e.id, e.source_id, e.segment_id, e.extraction_type, e.description,
                   e.evidence_quote, e.speaker, e.timestamp, s.title
            FROM extractions e
            JOIN sources s ON e.source_id = s.id
            WHERE e.review_status = 'APPROVED' AND s.date = ?;
            """,
            (for_date,)
        )
        extractions = [dict(row) for row in cursor.fetchall()]

        # 2. Fetch chat signals for target date (excluding noise)
        cursor.execute(
            """
            SELECT c.id, c.source_id, c.segment_id, c.classification, c.confidence,
                   seg.text, seg.speaker, seg.timestamp, s.title
            FROM chat_signals c
            JOIN segments seg ON c.segment_id = seg.id
            JOIN sources s ON c.source_id = s.id
            WHERE c.classification != 'noise' AND s.date = ?;
            """,
            (for_date,)
        )
        chat_signals = [dict(row) for row in cursor.fetchall()]

        # Combine all items into a single numbered list for LLM context
        combined_items = []
        for ext in extractions:
            combined_items.append({
                "type": "extraction",
                "sub_type": ext["extraction_type"],
                "description": ext["description"],
                "speaker": ext["speaker"],
                "timestamp": ext["timestamp"],
                "quote": ext["evidence_quote"],
                "source_id": ext["source_id"],
                "segment_id": ext["segment_id"]
            })

        for sig in chat_signals:
            combined_items.append({
                "type": "chat_signal",
                "sub_type": sig["classification"],
                "description": sig["text"],
                "speaker": sig["speaker"],
                "timestamp": sig["timestamp"],
                "quote": sig["text"],
                "source_id": sig["source_id"],
                "segment_id": sig["segment_id"]
            })

        # If no items are approved or present for this date, return empty/placeholder response
        if not combined_items:
            # We still persist an empty/refused digest
            digest_id = f"dig_{uuid.uuid4()}"
            content = {
                "things_that_moved": [],
                "needs_attention": [],
                "to_decide": []
            }
            created_at = datetime.now(UTC).isoformat()
            db.execute(
                """
                INSERT INTO digests (id, channel_or_scope, date, content, created_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (digest_id, "daily", for_date, json.dumps(content), created_at)
            )
            db.commit()
            return {"id": digest_id, "date": for_date, "content": content}

        # Format context text
        context_lines = []
        for idx, item in enumerate(combined_items):
            context_lines.append(
                f"[Item {idx + 1}] Type: {item['type']} ({item['sub_type']}) | "
                f"Description: {item['description']} | Speaker: {item['speaker']} | "
                f"Time: {item['timestamp']} | Quote: \"{item['quote']}\""
            )
        items_text = "\n".join(context_lines)

        # 3. Call LLM
        prompt_template = self._load_prompt()
        prompt = prompt_template.format(items_text=items_text)

        try:
            llm_digest = self.llm_adapter.extract(prompt, LLMDigestOutput)
        except Exception as e:
            # If LLM call fails, raise error or return empty
            raise RuntimeError(f"Digest generation LLM call failed: {str(e)}") from e

        # 4. Parse citations programmatically from [Item X] tags in the text
        def enrich_list(summaries: List[str]) -> List[Dict[str, Any]]:
            enriched = []
            for summary in summaries:
                # Find all [Item X] mentions
                matches = re.findall(r"\[Item (\d+)\]", summary)
                citations = []
                # Clean tag from summary text
                clean_summary = re.sub(r"\s*\[Item \d+\]", "", summary).strip()
                
                for match in matches:
                    idx = int(match) - 1
                    if 0 <= idx < len(combined_items):
                        target = combined_items[idx]
                        citations.append({
                            "source_id": target["source_id"],
                            "segment_id": target["segment_id"],
                            "speaker": target["speaker"],
                            "timestamp": target["timestamp"],
                            "quote": target["quote"]
                        })
                
                enriched.append({
                    "summary": clean_summary,
                    "citations": citations
                })
            return enriched

        enriched_content = {
            "things_that_moved": enrich_list(llm_digest.things_that_moved),
            "needs_attention": enrich_list(llm_digest.needs_attention),
            "to_decide": enrich_list(llm_digest.to_decide)
        }

        # 5. Persist the digest in database
        digest_id = f"dig_{uuid.uuid4()}"
        created_at = datetime.now(UTC).isoformat()
        db.execute(
            """
            INSERT INTO digests (id, channel_or_scope, date, content, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                digest_id,
                "daily",
                for_date,
                json.dumps(enriched_content),
                created_at
            )
        )
        db.commit()

        return {
            "id": digest_id,
            "channel_or_scope": "daily",
            "date": for_date,
            "content": enriched_content,
            "created_at": created_at
        }
