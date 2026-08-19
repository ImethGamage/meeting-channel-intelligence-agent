from pydantic import BaseModel, Field
from typing import List

class MeetingMetadata(BaseModel):
    title: str = Field(..., description="The title of the meeting")
    date: str = Field(..., description="The date of the meeting (e.g., YYYY-MM-DD)")
    participants: List[str] = Field(..., description="List of participant names")
    consent: bool = Field(..., description="Must be explicitly True to process the meeting transcript")

class SourceIngestionRequest(BaseModel):
    metadata: MeetingMetadata
    transcript: str = Field(..., description="Raw text transcript of the meeting")

class Segment(BaseModel):
    speaker: str = Field(..., description="Name of the speaker")
    timestamp: str = Field(..., description="Timestamp of the statement, e.g. [HH:MM:SS] or [MM:SS]")
    text: str = Field(..., description="The spoken text")
    order_index: int = Field(..., description="Sequential position in the transcript, starting from 0")

class SourceIngestionResponse(BaseModel):
    metadata: MeetingMetadata
    segments: List[Segment]
