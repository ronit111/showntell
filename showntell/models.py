"""Core data models and timestamp utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class TimestampedSegment:
    """A segment of transcript text anchored to a timestamp."""

    timestamp_str: str
    timestamp_seconds: float
    text: str


@dataclass
class DeicticCue:
    """A detected deictic reference in the transcript."""

    timestamp_str: str
    timestamp_seconds: float
    pattern_category: str
    matched_text: str
    context: str


@dataclass
class ExtractedFrame:
    """A video frame extracted at a specific timestamp."""

    timestamp_str: str
    timestamp_seconds: float
    frame_path: str
    surrounding_transcript: str


def parse_timestamp(ts: str) -> float:
    """Convert a timestamp string to seconds.

    Supports:
        M:SS            -> 1:23
        MM:SS           -> 01:23
        H:MM:SS         -> 1:23:45
        HH:MM:SS        -> 01:23:45
        HH:MM:SS,mmm    -> 01:23:45,678 (SRT)
        HH:MM:SS.mmm    -> 01:23:45.678 (VTT)
    """
    # Strip and normalize separators
    ts = ts.strip()

    # Handle SRT/VTT milliseconds: HH:MM:SS,mmm or HH:MM:SS.mmm
    ms = 0.0
    ms_match = re.match(r'^([\d:]+)[,.](\d+)$', ts)
    if ms_match:
        ts = ms_match.group(1)
        ms_digits = ms_match.group(2)
        ms = int(ms_digits) / (10 ** len(ms_digits))

    parts = ts.split(':')
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1]) + ms
    elif len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2]) + ms
    return ms


def format_timestamp(seconds: float) -> str:
    """Convert seconds to M:SS or H:MM:SS string."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"
