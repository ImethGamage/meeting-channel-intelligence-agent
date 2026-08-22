import os
import sqlite3
import json
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from backend.app.adapters.llm.base import LLMAdapter
from backend.app.adapters.llm.factory import get_llm_adapter
from backend.app.schemas.qa_schemas import Citation, QAResponse

PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

class LLMQAOutput(BaseModel):
    status: str
    answer: Optional[str] = None

class QAService:
    def __init__(self, llm_adapter: Optional[LLMAdapter] = None):
        self.llm_adapter = llm_adapter or get_llm_adapter()

    def _load_prompt(self) -> str:
        path = os.path.join(PROMPTS_DIR, "answer_question.txt")
        if not os.path.exists(path):
            raise FileNotFoundError(f"QA prompt template not found at: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def search_segments(self, db: sqlite3.Connection, question: str) -> List[Dict[str, Any]]:
        """
        Searches SQLite segments_fts table for relevant excerpts.
        """
        # Clean up question to build keyword MATCH terms
        cleaned = "".join(c if c.isalnum() or c.isspace() else " " for c in question).strip()
        words = [f'"{w}"' for w in cleaned.split() if len(w) > 2]
        if not words:
            words = [f'"{w}"' for w in cleaned.split() if w]
        if not words:
            return []

        search_expr = " OR ".join(words)
        cursor = db.cursor()
        
        try:
            cursor.execute(
                """
                SELECT text, source_id, segment_id, speaker, timestamp FROM segments_fts
                WHERE segments_fts MATCH ? LIMIT 5;
                """,
                (search_expr,)
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.OperationalError:
            # Fallback to simple LIKE search if MATCH fails
            terms = " ".join(cleaned.split())
            cursor.execute(
                """
                SELECT text, source_id, segment_id, speaker, timestamp FROM segments_fts
                WHERE text LIKE ? LIMIT 5;
                """,
                (f"%{terms}%",)
            )
            return [dict(row) for row in cursor.fetchall()]

    def answer_question(self, db: sqlite3.Connection, question: str) -> QAResponse:
        """
        Retrieves matching segments, queries the LLM with context, and returns QAResponse.
        """
        # 1. Search DB using FTS5
        matching_rows = self.search_segments(db, question)
        
        # If no results found, return NOT_FOUND directly without calling LLM
        if not matching_rows:
            return QAResponse(status="NOT_FOUND", answer=None, citations=[])

        # 2. Format context for prompt
        context_parts = []
        for idx, row in enumerate(matching_rows):
            context_parts.append(
                f"[{idx+1}] Source: {row['source_id']} | Speaker: {row['speaker']} | Time: {row['timestamp']}\nQuote: \"{row['text']}\""
            )
        context_text = "\n\n".join(context_parts)

        # 3. Load prompt template and call LLM
        prompt_template = self._load_prompt()
        prompt = prompt_template.format(context_text=context_text, question=question)

        try:
            llm_result = self.llm_adapter.extract(prompt, LLMQAOutput)
        except Exception:
            # Fallback to NOT_FOUND if LLM fails
            return QAResponse(status="NOT_FOUND", answer=None, citations=[])

        if llm_result.status != "ANSWERED" or not llm_result.answer:
            return QAResponse(status="NOT_FOUND", answer=None, citations=[])

        # 4. Map citations programmatically from the retrieved segments
        citations = []
        for row in matching_rows:
            # Return citation if the answer relates to the segment
            citations.append(
                Citation(
                    source_id=row["source_id"],
                    segment_id=row["segment_id"],
                    speaker=row["speaker"],
                    timestamp=row["timestamp"],
                    quote=row["text"]
                )
            )

        return QAResponse(
            status="ANSWERED",
            answer=llm_result.answer,
            citations=citations
        )
