import sqlite3
from typing import List
from fastapi import APIRouter, HTTPException, Depends, status
from backend.app.database import get_db
from backend.app.services.tracker_write_service import TrackerWriteService
from backend.app.adapters.tracker.mock_tracker_adapter import MockTrackerAdapter

router = APIRouter()
tracker_service = TrackerWriteService()

@router.post(
    "/tracker/send/{extraction_id}",
    status_code=status.HTTP_200_OK,
)
def send_to_tracker(
    extraction_id: str,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Sends an approved action item extraction to the task tracker.
    """
    try:
        # Resolve MockTrackerAdapter with db connection
        adapter = MockTrackerAdapter(db)
        result = tracker_service.send_to_tracker(db, extraction_id, adapter)
        return {"status": "success", "tracker_item": result}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send to tracker: {str(e)}"
        )

@router.get(
    "/tracker",
    status_code=status.HTTP_200_OK,
)
def list_tracker_items(db: sqlite3.Connection = Depends(get_db)):
    """
    Lists all mock tracker items.
    """
    try:
        adapter = MockTrackerAdapter(db)
        return adapter.list_items()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list tracker items: {str(e)}"
        )
