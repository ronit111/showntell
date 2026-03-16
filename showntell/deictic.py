"""Deictic pattern detection, density analysis, and trigger logic."""

from __future__ import annotations

import importlib.resources
import json
import re
from pathlib import Path

from showntell.models import DeicticCue, TimestampedSegment


def load_patterns(
    language: str = "en",
    custom_path: Path | str | None = None,
) -> list[tuple[re.Pattern, str]]:
    """Load and compile deictic patterns from a JSON file.

    Args:
        language: Pattern language code (default: 'en'). Looks for
            bundled patterns/<language>.json first, then
            ~/.config/showntell/patterns/<language>.json.
        custom_path: Explicit path to a patterns JSON file. Overrides language.

    Returns:
        List of (compiled_regex, category) tuples.
    """
    if custom_path:
        path = Path(custom_path)
        data = json.loads(path.read_text())
    else:
        # Try bundled package data first
        try:
            ref = importlib.resources.files("showntell") / "patterns" / f"{language}.json"
            data = json.loads(ref.read_text(encoding="utf-8"))
        except (FileNotFoundError, TypeError):
            # Fall back to user config
            path = Path.home() / ".config" / "showntell" / "patterns" / f"{language}.json"
            if not path.exists():
                raise FileNotFoundError(
                    f"No pattern file found for language '{language}'. "
                    f"Looked in package data and {path}"
                )
            data = json.loads(path.read_text())

    return [
        (re.compile(p["pattern"], re.IGNORECASE), p["category"])
        for p in data["patterns"]
    ]


# Default patterns (loaded lazily)
_default_patterns: list[tuple[re.Pattern, str]] | None = None


def _get_default_patterns() -> list[tuple[re.Pattern, str]]:
    global _default_patterns
    if _default_patterns is None:
        _default_patterns = load_patterns("en")
    return _default_patterns


def detect_deictic_cues(
    segments: list[TimestampedSegment],
    patterns: list[tuple[re.Pattern, str]] | None = None,
) -> list[DeicticCue]:
    """Scan transcript segments for deictic references.

    Args:
        segments: Parsed transcript segments.
        patterns: Compiled pattern list. Uses English defaults if None.

    Returns:
        List of detected deictic cues with timestamps and context.
    """
    if patterns is None:
        patterns = _get_default_patterns()

    cues = []
    for seg in segments:
        for compiled_re, category in patterns:
            for match in compiled_re.finditer(seg.text):
                start = max(0, match.start() - 60)
                end = min(len(seg.text), match.end() + 60)
                context = seg.text[start:end].strip()

                cues.append(DeicticCue(
                    timestamp_str=seg.timestamp_str,
                    timestamp_seconds=seg.timestamp_seconds,
                    pattern_category=category,
                    matched_text=match.group(),
                    context=context,
                ))
    return cues


def calculate_density(
    cues: list[DeicticCue], segments: list[TimestampedSegment]
) -> float:
    """Calculate unique deictic cue timestamps per minute of video."""
    if not segments:
        return 0.0
    max_ts = max(s.timestamp_seconds for s in segments)
    if max_ts == 0:
        return 0.0
    duration_minutes = max_ts / 60.0
    unique_timestamps = len(set(c.timestamp_seconds for c in cues))
    return unique_timestamps / duration_minutes


def should_trigger(
    cues: list[DeicticCue],
    segments: list[TimestampedSegment],
    density: float,
    density_threshold: float = 0.5,
    min_cues: int = 5,
) -> bool:
    """Determine if visual extraction should auto-trigger.

    Uses two signals:
    - Density: unique cue timestamps per minute (threshold: 0.5)
    - Coverage: proportion of transcript segments containing cues

    Triggers when density >= threshold AND at least min_cues unique timestamps,
    OR when cue coverage exceeds 40% of segments.
    """
    unique_timestamps = len(set(c.timestamp_seconds for c in cues))
    cue_ts_set = set(c.timestamp_seconds for c in cues)
    segments_with_cues = sum(1 for s in segments if s.timestamp_seconds in cue_ts_set)
    coverage = segments_with_cues / len(segments) if segments else 0

    if density >= density_threshold and unique_timestamps >= min_cues:
        return True

    if coverage >= 0.4 and unique_timestamps >= 3:
        return True

    return False


def merge_timestamps(
    cues: list[DeicticCue], window: float = 5.0
) -> list[tuple[float, str, str]]:
    """Merge cues within a time window, keeping first occurrence.

    Returns list of (timestamp_seconds, timestamp_str, context).
    """
    if not cues:
        return []

    sorted_cues = sorted(cues, key=lambda c: c.timestamp_seconds)
    merged = []
    last_ts = -window - 1

    for cue in sorted_cues:
        if cue.timestamp_seconds - last_ts >= window:
            merged.append((cue.timestamp_seconds, cue.timestamp_str, cue.context))
            last_ts = cue.timestamp_seconds

    return merged


def summarize_categories(cues: list[DeicticCue]) -> dict[str, int]:
    """Count cues by category."""
    counts: dict[str, int] = {}
    for c in cues:
        counts[c.pattern_category] = counts.get(c.pattern_category, 0) + 1
    return counts
