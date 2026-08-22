import uuid
import sqlite3
from typing import List
from fastapi import APIRouter, HTTPException, status, Depends
from backend.app.schemas.source_schemas import (
    SourceIngestionRequest,
    SourceIngestionResponse,
    StoredSourceSummary,
    StoredSourceResponse
)
from backend.app.schemas.chat_schemas import ChatIngestionRequest
from backend.app.services.consent_service import ConsentService, ConsentRefusedError
from backend.app.services.ingestion_service import IngestionService, MalformedTranscriptError
from backend.app.services.source_persistence_service import SourcePersistenceService
from backend.app.services.extraction_service import ExtractionService
from backend.app.services.chat_ingestion_service import ChatIngestionService
from backend.app.database import get_db

router = APIRouter()

# Initialize services (keeping it simple as per instructions)
consent_service = ConsentService()
ingestion_service = IngestionService()
persistence_service = SourcePersistenceService()

@router.get("/health", status_code=status.HTTP_200_OK)
def health_check():
    """Simple health check endpoint returning system status."""
    return {"status": "ok"}

@router.post(
    "/sources",
    response_model=SourceIngestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_source(payload: SourceIngestionRequest, db: sqlite3.Connection = Depends(get_db)):
    """
    Accepts raw transcript text along with metadata.
    Enforces consent validation, parses the transcript into structured segments,
    and persists everything to SQLite database.
    """
    source_id = f"src_{uuid.uuid4()}"

    # 1. Consent Gate Check (raised ConsentRefusedError triggers 403 and persists refusal details)
    try:
        consent_service.verify_consent(payload.metadata)
    except ConsentRefusedError as e:
        refusal_reason = str(e)
        try:
            persistence_service.save_refused_source(db, source_id, payload.metadata, refusal_reason)
        except Exception as db_err:
            # If database persistence itself fails, we raise an HTTP 500
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error during refusal logging: {str(db_err)}"
            )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=refusal_reason
        )

    # 2. Transcript Parsing & Normalization (raised MalformedTranscriptError triggers 400)
    try:
        normalized_segments = ingestion_service.normalize_transcript(payload.transcript)
    except MalformedTranscriptError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    # 3. Add generated IDs to segments
    for segment in normalized_segments:
        segment.id = f"seg_{uuid.uuid4()}"

    # 4. SQLite persistence
    try:
        persistence_service.save_ingested_source(db, source_id, payload.metadata, normalized_segments)
    except Exception as db_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database storage failed: {str(db_err)}"
        )

    # 5. Build and return structured response
    return SourceIngestionResponse(
        source_id=source_id,
        metadata=payload.metadata,
        segments=normalized_segments
    )

# Chat ingestion endpoint
chat_ingestion_service = ChatIngestionService()

@router.post(
    "/sources/chat",
    status_code=status.HTTP_201_CREATED,
)
def ingest_chat(
    payload: ChatIngestionRequest,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Ingests chat export file, excludes DMs, indexes channel messages, and classifies signals.
    """
    try:
        return chat_ingestion_service.ingest_chat_channel(db, payload)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat ingestion failed: {str(e)}"
        )

@router.get(
    "/sources",
    response_model=List[StoredSourceSummary],
    status_code=status.HTTP_200_OK,
)
def list_sources(db: sqlite3.Connection = Depends(get_db)):
    """
    Retrieves all stored sources summary from the database.
    """
    try:
        return persistence_service.list_sources(db)
    except Exception as db_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database list failed: {str(db_err)}"
        )

@router.get(
    "/sources/{source_id}",
    response_model=StoredSourceResponse,
    status_code=status.HTTP_200_OK,
)
def get_source(source_id: str, db: sqlite3.Connection = Depends(get_db)):
    """
    Retrieves details of a single source along with its ordered segments.
    """
    try:
        source_details = persistence_service.get_source(db, source_id)
    except Exception as db_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database lookup failed: {str(db_err)}"
        )

    if not source_details:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source with ID {source_id} not found."
        )
    return source_details


# Extraction endpoints
extraction_service = ExtractionService()

@router.post(
    "/sources/{source_id}/extract",
    status_code=status.HTTP_200_OK,
)
def extract_source(
    source_id: str,
    extraction_type: str = "action",
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Triggers LLM extraction for the source based on extraction_type ('action', 'decision', 'risk').
    """
    try:
        results = extraction_service.run_extraction(db, source_id, extraction_type)
        return {"message": f"Extraction completed. Extracted {len(results)} candidate(s).", "results": results}
    except ConsentRefusedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Extraction failed: {str(e)}"
        )

@router.get(
    "/sources/{source_id}/extractions",
    status_code=status.HTTP_200_OK,
)
def get_source_extractions(
    source_id: str,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Retrieves stored extractions (actions, decisions, risks) for a given source.
    """
    try:
        # Check source exists
        source = persistence_service.get_source(db, source_id)
        if not source:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Source with ID {source_id} not found."
            )
        
        rows = persistence_service.list_extractions_by_source(db, source_id)
        
        import json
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
    except HTTPException:
        raise
    except Exception as db_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database list extractions failed: {str(db_err)}"
        )

