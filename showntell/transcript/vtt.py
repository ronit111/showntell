"""Parser for WebVTT transcript files.

VTT structure:
    WEBVTT

    [optional cue identifier]
    HH:MM:SS.mmm --> HH:MM:SS.mmm [optional settings]
    <text line 1>
    <text line 2>

    ...

Note: VTT uses a period before milliseconds (HH:MM:SS.mmm), unlike SRT's comma.
Only the start timestamp is used. Inline tags (<c>, <i>, <b>, etc.) are stripped.
Multi-line cue text is joined with a single space.
"""

from __future__ import annotations

import re

from showntell.models import TimestampedSegment, parse_timestamp

# Matches VTT timing lines; captures the start timestamp.
# The start may be MM:SS.mmm or HH:MM:SS.mmm.
_TIMING_PATTERN = re.compile(
    r'^(?:\d{2}:)?\d{2}:\d{2}\.\d{3}\s*-->'
)

# Captures just the start timestamp from a timing line.
_START_TIMESTAMP_PATTERN = re.compile(
    r'^((?:\d{2}:)?\d{2}:\d{2}\.\d{3})'
)

# Strips VTT/HTML inline tags such as <c>, </c>, <i>, <b>, <ruby>, etc.
_TAG_PATTERN = re.compile(r'<[^>]+>')


def _strip_tags(text: str) -> str:
    return _TAG_PATTERN.sub('', text)


def parse_vtt(text: str) -> list[TimestampedSegment]:
    """Parse a WebVTT-formatted transcript string into timestamped segments.

    Args:
        text: Raw VTT file content.

    Returns:
        Ordered list of TimestampedSegment objects. Returns an empty list for
        blank or unrecognised input.
    """
    if not text or not text.strip():
        return []

    segments: list[TimestampedSegment] = []

    # Split into blocks on blank lines, then drop the WEBVTT header block.
    blocks = re.split(r'\n\s*\n', text.strip())
    cue_blocks = [b for b in blocks if not b.strip().startswith('WEBVTT')]

    for block in cue_blocks:
        lines = [line.rstrip() for line in block.strip().splitlines()]
        if not lines:
            continue

        # Find the timing line. It may be preceded by an optional cue identifier.
        timing_line_index: int | None = None
        for i, line in enumerate(lines):
            if _TIMING_PATTERN.match(line):
                timing_line_index = i
                break

        if timing_line_index is None:
            continue

        start_match = _START_TIMESTAMP_PATTERN.match(lines[timing_line_index])
        if not start_match:
            continue

        timestamp_str = start_match.group(1)

        # All lines after the timing line are cue text.
        raw_text_lines = lines[timing_line_index + 1:]
        combined_text = ' '.join(
            _strip_tags(line).strip()
            for line in raw_text_lines
            if line.strip()
        ).strip()

        if not combined_text:
            continue

        segments.append(
            TimestampedSegment(
                timestamp_str=timestamp_str,
                timestamp_seconds=parse_timestamp(timestamp_str),
                text=combined_text,
            )
        )

    return segments
