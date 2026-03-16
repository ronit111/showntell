"""Parser for SubRip (SRT) transcript files.

SRT structure:
    <sequence_number>
    HH:MM:SS,mmm --> HH:MM:SS,mmm
    <text line 1>
    <text line 2>
    <blank line>
    ...

Only the start timestamp is used. HTML formatting tags are stripped.
Multi-line cue text is joined with a single space.
"""

from __future__ import annotations

import re

from showntell.models import TimestampedSegment, parse_timestamp

# Matches the timing line; captures the start timestamp.
_TIMING_PATTERN = re.compile(
    r'^(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*\d{2}:\d{2}:\d{2}[,\.]\d{3}',
)

# Strips HTML tags such as <i>, </i>, <b>, <font color="...">, etc.
_HTML_TAG_PATTERN = re.compile(r'<[^>]+>')


def _strip_html(text: str) -> str:
    return _HTML_TAG_PATTERN.sub('', text)


def parse_srt(text: str) -> list[TimestampedSegment]:
    """Parse an SRT-formatted transcript string into timestamped segments.

    Args:
        text: Raw SRT file content.

    Returns:
        Ordered list of TimestampedSegment objects. Returns an empty list for
        blank or unrecognised input.
    """
    if not text or not text.strip():
        return []

    segments: list[TimestampedSegment] = []

    # SRT blocks are separated by one or more blank lines.
    blocks = re.split(r'\n\s*\n', text.strip())

    for block in blocks:
        lines = [line.rstrip() for line in block.strip().splitlines()]
        if len(lines) < 2:
            continue

        # Find the timing line — it may follow an optional sequence number.
        timing_line_index: int | None = None
        for i, line in enumerate(lines):
            if _TIMING_PATTERN.match(line):
                timing_line_index = i
                break

        if timing_line_index is None:
            continue

        timing_match = _TIMING_PATTERN.match(lines[timing_line_index])
        timestamp_str = timing_match.group(1)  # type: ignore[union-attr]

        # All lines after the timing line are cue text.
        raw_text_lines = lines[timing_line_index + 1:]
        combined_text = ' '.join(
            _strip_html(line).strip()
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
