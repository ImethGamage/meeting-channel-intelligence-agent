from fastapi import APIRouter, HTTPException, status
from backend.app.schemas.source_schemas import SourceIngestionRequest, SourceIngestionResponse
from backend.app.services.consent_service import ConsentService, ConsentRefusedError
from backend.app.services.ingestion_service import IngestionService, MalformedTranscriptError

router = APIRouter()

# Initialize services (keeping it simple as per instructions)
consent_service = ConsentService()
ingestion_service = IngestionService()

@router.get("/health", status_code=status.HTTP_200_OK)
def health_check():
    """Simple health check endpoint returning system status."""
    return {"status": "ok"}

@router.post(
    "/sources",
    response_model=SourceIngestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_source(payload: SourceIngestionRequest):
    """
    Accepts raw transcript text along with metadata.
    Enforces consent validation and parses the transcript into structured, ordered segments.
    """
    # 1. Consent Gate Check (raised ConsentRefusedError triggers 403)
    try:
        consent_service.verify_consent(payload.metadata)
    except ConsentRefusedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )

    # 2. Transcript Parsing & Normalization (raised MalformedTranscriptError triggers 400)
    try:
        normalized_segments = ingestion_service.normalize_transcript(payload.transcript)
    except MalformedTranscriptError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    # 3. Build and return structured response
    return SourceIngestionResponse(
        metadata=payload.metadata,
        segments=normalized_segments
    )
