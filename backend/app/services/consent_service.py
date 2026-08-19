from backend.app.schemas.source_schemas import MeetingMetadata

class ConsentRefusedError(ValueError):
    """Exception raised when consent is not explicitly granted (consent is not True)."""
    pass

class ConsentService:
    """Service to handle compliance and consent-related checks."""

    def verify_consent(self, metadata: MeetingMetadata) -> None:
        """
        Verify that the consent flag is explicitly set to True in the metadata.
        If consent is False, stops execution immediately and raises ConsentRefusedError.
        """
        if not metadata.consent:
            raise ConsentRefusedError(
                "Processing refused: consent was not explicitly granted."
            )
