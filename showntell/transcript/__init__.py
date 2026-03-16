"""Transcript parsing with auto-detection.

Supported formats
-----------------
srt          SubRip (.srt)
vtt          WebVTT (.vtt)
defuddle     Defuddle bold-timestamp format
youtube_json YouTube API JSON transcript
whisper_json OpenAI Whisper JSON output

Detection order
---------------
1. File extension  — .srt → srt, .vtt → vtt, .json → inspect content
2. Content probes  — in priority order (see _probe_format)
"""

from __future__ import annotations

import json
import re

from showntell.models import TimestampedSegment
from showntell.transcript.defuddle import parse_defuddle
from showntell.transcript.srt import parse_srt
from showntell.transcript.vtt import parse_vtt
from showntell.transcript.youtube_json import parse_youtube_json
from showntell.transcript.whisper_json import parse_whisper_json

__all__ = ['auto_detect', 'parse']

_FORMAT_NAMES = frozenset({'srt', 'vtt', 'defuddle', 'youtube_json', 'whisper_json'})

# Matches the SRT sequence-number + timing line pair.
_SRT_PROBE = re.compile(
    r'^\d+\s*\n\d{2}:\d{2}:\d{2}[,\.]\d{3}\s*-->',
    re.MULTILINE,
)

# Matches a defuddle timestamp marker anywhere in the text.
_DEFUDDLE_PROBE = re.compile(r'\*\*\d{1,2}:\d{2}')


def _probe_format(text: str) -> str:
    """Infer the transcript format from content alone."""
    stripped = text.strip()

    if stripped.startswith('WEBVTT'):
        return 'vtt'

    if _SRT_PROBE.search(stripped):
        return 'srt'

    # JSON-based formats — try to parse and inspect structure.
    if stripped.startswith(('[', '{')):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            data = None

        if data is not None:
            if isinstance(data, list) and data and isinstance(data[0], dict):
                if 'text' in data[0] and 'start' in data[0]:
                    return 'youtube_json'

            if isinstance(data, dict) and 'segments' in data:
                return 'whisper_json'

            if isinstance(data, list) and data and isinstance(data[0], dict):
                if 'start' in data[0] and 'end' in data[0] and 'text' in data[0]:
                    return 'whisper_json'

    if _DEFUDDLE_PROBE.search(stripped):
        return 'defuddle'

    return 'srt'


def _format_from_extension(file_path: str) -> str | None:
    """Return a format name based on the file extension, or None."""
    lower = file_path.lower()
    if lower.endswith('.srt'):
        return 'srt'
    if lower.endswith('.vtt'):
        return 'vtt'
    if lower.endswith('.json'):
        return None  # Need content inspection to distinguish JSON subtypes.
    return None


def auto_detect(text: str, file_path: str | None = None) -> str:
    """Detect the transcript format of the given text.

    Detection is attempted in this order:
        1. File extension (if ``file_path`` is provided).
        2. Content-based probing.

    Args:
        text: Raw transcript content.
        file_path: Optional path to the source file (used for extension hints).

    Returns:
        One of: ``'srt'``, ``'vtt'``, ``'defuddle'``, ``'youtube_json'``,
        ``'whisper_json'``.
    """
    if file_path:
        extension_format = _format_from_extension(file_path)
        if extension_format is not None:
            return extension_format

    return _probe_format(text)


def parse(
    text: str,
    format: str | None = None,  # noqa: A002  — mirrors public API surface
    file_path: str | None = None,
) -> list[TimestampedSegment]:
    """Parse a transcript string into timestamped segments.

    Format auto-detection is used when ``format`` is ``None``. Explicit
    ``format`` values skip detection entirely.

    Args:
        text: Raw transcript content.
        format: One of ``'srt'``, ``'vtt'``, ``'defuddle'``,
            ``'youtube_json'``, ``'whisper_json'``. Pass ``None`` to
            auto-detect.
        file_path: Optional path hint used during auto-detection (file
            extension is inspected).

    Returns:
        Ordered list of TimestampedSegment objects.

    Raises:
        ValueError: If ``format`` is an unrecognised format name.
    """
    if not text or not text.strip():
        return []

    resolved_format = format or auto_detect(text, file_path=file_path)

    if resolved_format not in _FORMAT_NAMES:
        raise ValueError(
            f"Unknown transcript format {resolved_format!r}. "
            f"Valid options: {sorted(_FORMAT_NAMES)}"
        )

    dispatch = {
        'srt': parse_srt,
        'vtt': parse_vtt,
        'defuddle': parse_defuddle,
        'youtube_json': parse_youtube_json,
        'whisper_json': parse_whisper_json,
    }

    return dispatch[resolved_format](text)
