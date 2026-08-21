from pydantic import BaseModel, Field
from typing import List, Optional

class MeetingMetadata(BaseModel):
    title: str = Field(..., description="The title of the meeting")
    date: str = Field(..., description="The date of the meeting (e.g., YYYY-MM-DD)")
    participants: List[str] = Field(..., description="List of participant names")
    consent: bool = Field(..., description="Must be explicitly True to process the meeting transcript")

class SourceIngestionRequest(BaseModel):
    metadata: MeetingMetadata
    transcript: str = Field(..., description="Raw text transcript of the meeting")

class Segment(BaseModel):
    id: Optional[str] = Field(None, description="Segment ID")
    speaker: str = Field(..., description="Name of the speaker")
    timestamp: str = Field(..., description="Timestamp of the statement, e.g. [HH:MM:SS] or [MM:SS]")
    text: str = Field(..., description="The spoken text")
    order_index: int = Field(..., description="Sequential position in the transcript, starting from 0")

class SourceIngestionResponse(BaseModel):
    source_id: str = Field(..., description="Generated stable unique ID for the source")
    metadata: MeetingMetadata
    segments: List[Segment]

class StoredSourceSummary(BaseModel):
    id: str = Field(..., description="Source ID")
    type: str = Field(..., description="Type of source, e.g. meeting")
    title: str = Field(..., description="Title of the meeting")
    date: str = Field(..., description="Date of the meeting")
    participants: List[str] = Field(..., description="List of participant names")
    consent: bool = Field(..., description="Consent status")
    status: str = Field(..., description="Ingestion status")
    created_at: str = Field(..., description="Creation timestamp")

class StoredSourceResponse(BaseModel):
    id: str = Field(..., description="Source ID")
    type: str = Field(..., description="Type of source")
    title: str = Field(..., description="Title of the meeting")
    date: str = Field(..., description="Date of the meeting")
    participants: List[str] = Field(..., description="List of participant names")
    consent: bool = Field(..., description="Consent status")
    status: str = Field(..., description="Ingestion status")
    refusal_reason: Optional[str] = Field(None, description="Reason for refusal if status is refused")
    created_at: str = Field(..., description="Creation timestamp")
    segments: List[Segment]
