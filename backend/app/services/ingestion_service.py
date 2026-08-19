import re
from typing import List
from backend.app.schemas.source_schemas import Segment

class MalformedTranscriptError(ValueError):
    """Exception raised when a line in the transcript does not conform to the expected format."""
    pass

class IngestionService:
    """Service to process and normalize meeting transcripts."""

    # Matches [HH:MM:SS] Speaker: Text or [MM:SS] Speaker: Text
    LINE_REGEX = re.compile(r"^\[(\d{2}:\d{2}:\d{2}|\d{2}:\d{2})\]\s*([^:]+):\s*(.*)$")

    def normalize_transcript(self, raw_transcript: str) -> List[Segment]:
        """
        Normalize a raw text transcript into ordered Segment schemas.
        Skips empty lines, and validates that all non-empty lines match the pattern:
        [timestamp] Speaker: Text
        Raises MalformedTranscriptError if any non-empty line is malformed.
        """
        segments: List[Segment] = []
        lines = raw_transcript.splitlines()
        order_index = 0

        for line_num, line in enumerate(lines, start=1):
            stripped_line = line.strip()
            if not stripped_line:
                continue

            match = self.LINE_REGEX.match(stripped_line)
            if not match:
                raise MalformedTranscriptError(
                    f"Line {line_num} is malformed: '{stripped_line}'. Expected format: '[timestamp] Speaker: Text'"
                )

            timestamp, speaker, text = match.groups()
            segments.append(
                Segment(
                    speaker=speaker.strip(),
                    timestamp=timestamp.strip(),
                    text=text.strip(),
                    order_index=order_index,
                )
            )
            order_index += 1

        return segments
