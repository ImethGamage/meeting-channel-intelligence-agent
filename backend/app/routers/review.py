import sqlite3
import json
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel

from backend.app.database import get_db
from backend.app.services.review_service import ReviewService
from backend.app.services.source_persistence_service import SourcePersistenceService

router = APIRouter()
review_service = ReviewService()
persistence_service = SourcePersistenceService()

class EditApproveRequest(BaseModel):
    reviewer: str = "human_reviewer"
    description: str
    owner: Optional[str] = "UNSPECIFIED"
    due_date: Optional[str] = "UNSPECIFIED"
    extra_fields: Optional[Dict[str, Any]] = None

class ApproveRejectRequest(BaseModel):
    reviewer: str = "human_reviewer"
    reason: Optional[str] = None

@router.get(
    "/review",
    status_code=status.HTTP_200_OK,
)
def get_pending_extractions(db: sqlite3.Connection = Depends(get_db)):
    """
    Retrieves all extractions that are currently PENDING.
    """
    try:
        rows = persistence_service.list_pending_extractions(db)
        extractions = []
        for row in rows:
            extra_fields = None
            if row.get("extra_fields"):
                try:
                    extra_fields = json.loads(row["extra_fields"])
                except Exception:
                    pass
            extractions.append({
                "id": row["id"],
                "source_id": row["source_id"],
                "segment_id": row["segment_id"],
                "extraction_type": row["extraction_type"],
                "description": row["description"],
                "owner": row.get("owner", "UNSPECIFIED") or "UNSPECIFIED",
                "due_date": row.get("due_date", "UNSPECIFIED") or "UNSPECIFIED",
                "evidence_quote": row["evidence_quote"],
                "speaker": row.get("speaker"),
                "timestamp": row.get("timestamp"),
                "confidence": row["confidence"],
                "raw_model_output": row.get("raw_model_output"),
                "review_status": row["review_status"],
                "reviewer": row.get("reviewer"),
                "reviewed_at": row.get("reviewed_at"),
                "extra_fields": extra_fields
            })
        return extractions
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database query failed: {str(e)}"
        )

@router.post(
    "/review/{extraction_id}/approve",
    status_code=status.HTTP_200_OK,
)
def approve_extraction(
    extraction_id: str,
    payload: ApproveRejectRequest,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Approves a pending extraction candidate.
    """
    try:
        review_service.approve(db, extraction_id, payload.reviewer)
        return {"status": "success", "message": f"Extraction {extraction_id} approved."}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post(
    "/review/{extraction_id}/edit",
    status_code=status.HTTP_200_OK,
)
def edit_approve_extraction(
    extraction_id: str,
    payload: EditApproveRequest,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Edits fields and approves a pending extraction candidate.
    """
    try:
        review_service.edit_and_approve(
            db,
            extraction_id=extraction_id,
            reviewer=payload.reviewer,
            description=payload.description,
            owner=payload.owner,
            due_date=payload.due_date,
            extra_fields=payload.extra_fields
        )
        return {"status": "success", "message": f"Extraction {extraction_id} edited and approved."}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post(
    "/review/{extraction_id}/reject",
    status_code=status.HTTP_200_OK,
)
def reject_extraction(
    extraction_id: str,
    payload: ApproveRejectRequest,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Rejects a pending extraction candidate.
    """
    try:
        review_service.reject(db, extraction_id, payload.reviewer, payload.reason)
        return {"status": "success", "message": f"Extraction {extraction_id} rejected."}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
