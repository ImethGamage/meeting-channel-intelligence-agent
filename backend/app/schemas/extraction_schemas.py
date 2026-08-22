from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

class ActionCandidate(BaseModel):
    description: str = Field(..., description="Verbatim description of the action item/commitment.")
    owner: str = Field(default="UNSPECIFIED", description="Name of the person responsible. If not explicitly identified, MUST be 'UNSPECIFIED'.")
    due_date: str = Field(default="UNSPECIFIED", description="Due date of the action. If not explicitly identified, MUST be 'UNSPECIFIED'.")
    evidence_quote: str = Field(..., description="The verbatim quote from the transcript segment containing this action item.")
    confidence: float = Field(..., description="Confidence score between 0.0 and 1.0.")

class DecisionCandidate(BaseModel):
    description: str = Field(..., description="Summary of the decision that was agreed/decided.")
    evidence_quote: str = Field(..., description="The verbatim quote from the transcript segment containing this decision.")
    confidence: float = Field(..., description="Confidence score between 0.0 and 1.0.")
    rationale: str = Field(default="UNSPECIFIED", description="Why the decision was made, if explicitly mentioned.")
    stated_by: str = Field(default="UNSPECIFIED", description="Who stated or proposed the final decision, if explicitly mentioned.")
    alternatives_discussed: str = Field(default="UNSPECIFIED", description="Other alternatives that were considered, if explicitly mentioned.")

class RiskCandidate(BaseModel):
    description: str = Field(..., description="Description of the risk or potential issue.")
    severity: str = Field(default="UNSPECIFIED", description="Severity (e.g., LOW, MEDIUM, HIGH, UNSPECIFIED).")
    affected_area: str = Field(default="UNSPECIFIED", description="The component or area affected by this risk.")
    evidence_quote: str = Field(..., description="The verbatim quote from the transcript segment containing this risk.")
    confidence: float = Field(..., description="Confidence score between 0.0 and 1.0.")

class ExtractionResponse(BaseModel):
    id: str
    source_id: str
    segment_id: Optional[str] = None
    extraction_type: str  # "action", "decision", "risk"
    description: str
    owner: Optional[str] = "UNSPECIFIED"
    due_date: Optional[str] = "UNSPECIFIED"
    evidence_quote: str
    speaker: Optional[str] = None
    timestamp: Optional[str] = None
    confidence: float
    extra_fields: Optional[Dict[str, Any]] = None  # parsed from JSON stored in database
    raw_model_output: Optional[str] = None
    review_status: str  # PENDING, APPROVED, REJECTED
    reviewer: Optional[str] = None
    reviewed_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
