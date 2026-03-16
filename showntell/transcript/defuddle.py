"""Parser for the defuddle transcript format.

Defuddle produces timestamped segments formatted as:
    **M:SS** · text
    **H:MM:SS** · text

Segments run until the next timestamp marker or end of string.
"""

from __future__ import annotations

import re

from showntell.models import TimestampedSegment, parse_timestamp

# Captures the timestamp and everything up to the next timestamp or end of input.
_SEGMENT_PATTERN = re.compile(
    r'\*\*(\d{1,2}:\d{2}(?::\d{2})?)\*\*\s*·?\s*(.*?)(?=\*\*\d{1,2}:\d{2}|\Z)',
    re.DOTALL,
)


def parse_defuddle(text: str) -> list[TimestampedSegment]:
    """Parse a defuddle-formatted transcript string into timestamped segments.

    Args:
        text: Raw defuddle transcript text.

    Returns:
        Ordered list of TimestampedSegment objects. Returns an empty list for
        blank or unrecognised input.
    """
    if not text or not text.strip():
        return []

    segments: list[TimestampedSegment] = []

    for match in _SEGMENT_PATTERN.finditer(text):
        timestamp_str = match.group(1).strip()
        raw_text = match.group(2).strip()

        if not raw_text:
            continue

        segments.append(
            TimestampedSegment(
                timestamp_str=timestamp_str,
                timestamp_seconds=parse_timestamp(timestamp_str),
                text=raw_text,
            )
        )

    return segments
