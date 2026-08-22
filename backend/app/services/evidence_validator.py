from typing import List, Optional, Tuple
from backend.app.schemas.source_schemas import Segment

class EvidenceValidator:
    @staticmethod
    def validate_quote(evidence_quote: str, segments: List[Segment]) -> Tuple[bool, Optional[Segment]]:
        """
        Validates if the evidence_quote exists as a verbatim substring of any segment text.
        If found, returns (True, matched_segment).
        Otherwise, returns (False, None).
        """
        if not evidence_quote:
            return False, None

        # Clean outer quotes in case the LLM wrapped the evidence quote in quotation marks
        cleaned_quote = evidence_quote.strip().strip('"').strip("'").strip()
        
        if not cleaned_quote:
            return False, None

        for segment in segments:
            if cleaned_quote in segment.text:
                return True, segment
        return False, None
