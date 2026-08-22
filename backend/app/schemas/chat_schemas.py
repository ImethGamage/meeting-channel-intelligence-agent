from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

class ChatMessageIngestion(BaseModel):
    message_id: str = Field(..., alias="message_id")
    channel: str
    author: str
    timestamp: str
    text: str
    is_dm: bool

    model_config = ConfigDict(populate_by_name=True)

class ChatIngestionRequest(BaseModel):
    messages: List[ChatMessageIngestion]

class ChatSignalCandidate(BaseModel):
    classification: str  # "decision", "blocker", "question", "request", "noise"
    confidence: float
