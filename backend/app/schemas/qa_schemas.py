from typing import List, Optional
from pydantic import BaseModel

class QARequest(BaseModel):
    question: str

class Citation(BaseModel):
    source_id: str
    segment_id: str
    speaker: str
    timestamp: str
    quote: str

class QAResponse(BaseModel):
    status: str  # "ANSWERED" or "NOT_FOUND"
    answer: Optional[str] = None
    citations: List[Citation] = []
