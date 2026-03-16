"""Scene change detection, timestamp merging, and gap filling."""

from __future__ import annotations

import re
import subprocess

from pathlib import Path

from showntell.models import TimestampedSegment, format_timestamp


def detect_scene_changes(
    video_path: Path, threshold: float = 0.3, max_scenes: int = 50
) -> list[float]:
    """Detect visual scene changes using ffmpeg's scene filter.

    Returns list of timestamps (seconds) where major visual transitions occur.
    Catches slide transitions, screen share toggles, new diagrams, etc.
    Entirely local — zero API cost.
    """
    try:
        result = subprocess.run([
            'ffmpeg',
            '-i', str(video_path),
            '-vf', f'select=gt(scene\\,{threshold}),showinfo',
            '-fps_mode', 'vfr',
            '-f', 'null',
            '-',
        ], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return []

    timestamps = []
    for line in result.stderr.splitlines():
        if 'pts_time:' not in line:
            continue
        match = re.search(r'pts_time:\s*([\d.]+)', line)
        if match:
            ts = float(match.group(1))
            if ts > 0:
                timestamps.append(ts)

    if len(timestamps) > max_scenes:
        step = len(timestamps) / max_scenes
        timestamps = [timestamps[int(i * step)] for i in range(max_scenes)]

    return timestamps


def merge_all_timestamps(
    deictic_timestamps: list[tuple[float, str, str]],
    scene_timestamps: list[float],
    segments: list[TimestampedSegment],
    window: float = 5.0,
) -> list[tuple[float, str, str, str]]:
    """Merge deictic and scene-change timestamps, deduplicating within a window.

    Returns list of (timestamp_seconds, timestamp_str, context, source).
    Source is 'deictic', 'scene', or 'both'.
    """
    merged: list[tuple[float, str, str, str]] = []
    used_times: list[float] = []

    for ts_sec, ts_str, context in deictic_timestamps:
        merged.append((ts_sec, ts_str, context, 'deictic'))
        used_times.append(ts_sec)

    for scene_ts in scene_timestamps:
        is_dup = any(abs(scene_ts - ut) < window for ut in used_times)
        if not is_dup:
            ts_str = format_timestamp(scene_ts)
            context = find_nearest_context(scene_ts, segments)
            merged.append((scene_ts, ts_str, context, 'scene'))
            used_times.append(scene_ts)

    merged.sort(key=lambda t: t[0])
    return merged


def find_nearest_context(
    timestamp: float, segments: list[TimestampedSegment]
) -> str:
    """Find the transcript segment closest to a given timestamp."""
    if not segments:
        return ''
    best = min(segments, key=lambda s: abs(s.timestamp_seconds - timestamp))
    return best.text[:120].strip()


def fill_gaps(
    timestamps: list[tuple[float, str, str, str]],
    segments: list[TimestampedSegment],
    video_duration: float,
    gap_threshold: float = 90.0,
) -> list[tuple[float, str, str, str]]:
    """Insert samples at midpoints of temporal gaps exceeding threshold.

    Ensures no stretch of the video goes unrepresented. Catches content
    shown without scene transitions or verbal cues (scrolling documents,
    static slides held for long periods, etc.).
    """
    if not timestamps or video_duration <= 0:
        return timestamps

    covered = sorted(set(t[0] for t in timestamps))

    fill_points: list[float] = []
    if covered[0] > gap_threshold:
        fill_points.append(covered[0] / 2)

    for i in range(len(covered) - 1):
        gap = covered[i + 1] - covered[i]
        if gap > gap_threshold:
            fill_points.append(covered[i] + gap / 2)

    if video_duration - covered[-1] > gap_threshold:
        fill_points.append(covered[-1] + (video_duration - covered[-1]) / 2)

    result = list(timestamps)
    for fp in fill_points:
        ts_str = format_timestamp(fp)
        context = find_nearest_context(fp, segments)
        result.append((fp, ts_str, context, 'gap_fill'))

    result.sort(key=lambda t: t[0])
    return result
