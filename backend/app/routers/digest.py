import sqlite3
import json
from datetime import datetime, UTC
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.app.database import get_db
from backend.app.services.digest_service import DigestService

router = APIRouter()
digest_service = DigestService()

class DigestRunRequest(BaseModel):
    date: Optional[str] = None

@router.post(
    "/digest/run",
    status_code=status.HTTP_200_OK,
)
def run_daily_digest(
    payload: Optional[DigestRunRequest] = None,
    date: Optional[str] = None,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Triggers digest generation manually.
    Accepts target date via JSON body or query parameter. Defaults to today's date in UTC.
    """
    # Resolve target date
    target_date = date
    if not target_date and payload:
        target_date = payload.date
    if not target_date:
        target_date = datetime.now(UTC).date().isoformat()

    try:
        return digest_service.generate_daily_digest(db, target_date)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate digest: {str(e)}"
        )

@router.get(
    "/digest/{date}",
    status_code=status.HTTP_200_OK,
)
def get_digest(
    date: str,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Retrieves the generated digest for a given date.
    """
    cursor = db.cursor()
    cursor.execute(
        """
        SELECT id, channel_or_scope, date, content, created_at
        FROM digests
        WHERE date = ?
        ORDER BY created_at DESC
        LIMIT 1;
        """,
        (date,)
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Digest for date {date} not found."
        )

    return {
        "id": row["id"],
        "channel_or_scope": row["channel_or_scope"],
        "date": row["date"],
        "content": json.loads(row["content"]),
        "created_at": row["created_at"]
    }
