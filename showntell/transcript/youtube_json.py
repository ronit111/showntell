"""Parser for YouTube API transcript JSON.

Expected structure:
    [
        {"text": "Hello world", "start": 0.0, "duration": 1.54},
        ...
    ]

The ``start`` field is a float representing seconds from the beginning of the
video. Timestamps are formatted back to M:SS or H:MM:SS strings.
"""

from __future__ import annotations

import json

from showntell.models import TimestampedSegment, format_timestamp


def parse_youtube_json(text: str) -> list[TimestampedSegment]:
    """Parse a YouTube API transcript JSON string into timestamped segments.

    Args:
        text: Raw JSON string containing a list of transcript entries.

    Returns:
        Ordered list of TimestampedSegment objects. Returns an empty list for
        blank, non-JSON, or structurally unexpected input.
    """
    if not text or not text.strip():
        return []

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    segments: list[TimestampedSegment] = []

    for entry in data:
        if not isinstance(entry, dict):
            continue

        raw_text = entry.get('text', '')
        start = entry.get('start')

        if not isinstance(raw_text, str) or start is None:
            continue

        try:
            start_seconds = float(start)
        except (TypeError, ValueError):
            continue

        cleaned_text = raw_text.strip()
        if not cleaned_text:
            continue

        timestamp_str = format_timestamp(start_seconds)

        segments.append(
            TimestampedSegment(
                timestamp_str=timestamp_str,
                timestamp_seconds=start_seconds,
                text=cleaned_text,
            )
        )

    return segments
