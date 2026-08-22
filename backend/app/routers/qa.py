import sqlite3
from fastapi import APIRouter, Depends, HTTPException, status
from backend.app.database import get_db
from backend.app.schemas.qa_schemas import QARequest, QAResponse
from backend.app.services.qa_service import QAService

router = APIRouter()
qa_service = QAService()

@router.post(
    "/qa",
    response_model=QAResponse,
    status_code=status.HTTP_200_OK,
)
def ask_question(
    payload: QARequest,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Answers a question based on indexed transcripts, listing actual source citations.
    """
    try:
        return qa_service.answer_question(db, payload.question)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"QA search failed: {str(e)}"
        )
