"""Parser for OpenAI Whisper JSON output.

Expected structures:

Full Whisper output:
    {
        "text": "Full transcript...",
        "segments": [
            {"id": 0, "start": 0.0, "end": 5.5, "text": "Hello world"},
            ...
        ],
        "language": "en"
    }

Segments array directly (for convenience when the caller slices the JSON):
    [
        {"id": 0, "start": 0.0, "end": 5.5, "text": "Hello world"},
        ...
    ]
"""

from __future__ import annotations

import json

from showntell.models import TimestampedSegment, format_timestamp


def _parse_segments(segments: list) -> list[TimestampedSegment]:
    """Convert a raw Whisper segments list into TimestampedSegment objects."""
    result: list[TimestampedSegment] = []

    for entry in segments:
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

        result.append(
            TimestampedSegment(
                timestamp_str=timestamp_str,
                timestamp_seconds=start_seconds,
                text=cleaned_text,
            )
        )

    return result


def parse_whisper_json(text: str) -> list[TimestampedSegment]:
    """Parse a Whisper JSON string into timestamped segments.

    Accepts either the full Whisper output envelope (dict with a ``segments``
    key) or a bare segments array.

    Args:
        text: Raw JSON string from Whisper output.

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

    if isinstance(data, list):
        # Bare segments array.
        return _parse_segments(data)

    if isinstance(data, dict):
        segments = data.get('segments')
        if isinstance(segments, list):
            return _parse_segments(segments)

    return []
