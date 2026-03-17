"""Main extraction and analysis pipelines."""

from __future__ import annotations

import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from showntell.models import (
    ExtractedFrame,
    TimestampedSegment,
    format_timestamp,
)
from showntell.transcript import parse as parse_transcript
from showntell.deictic import (
    calculate_density,
    detect_deictic_cues,
    load_patterns,
    merge_timestamps,
    should_trigger,
    summarize_categories,
)
from showntell.scene import (
    detect_scene_changes,
    fill_gaps,
    merge_all_timestamps,
)
from showntell.frames import (
    check_tool,
    download_video,
    extract_frame_at,
    get_video_duration,
)
from showntell.dedup import deduplicate_frames


def analyze(
    transcript: str,
    transcript_format: str | None = None,
    patterns_path: str | None = None,
    language: str = "en",
    source_language: str | None = None,
    density_threshold: float = 0.5,
    min_cues: int = 5,
    verbose: bool = False,
) -> dict:
    """Analyze a transcript for visual density without downloading anything.

    Args:
        source_language: Original language code before translation (e.g., 'ja').
            When set, results include translation metadata.

    Returns deictic density score, cue breakdown, and trigger decision.
    """
    def log(msg: str):
        if verbose:
            print(f"[showntell] {msg}", file=sys.stderr)

    resolved_format = None if transcript_format == "auto" else transcript_format
    segments = parse_transcript(transcript, format=resolved_format)
    log(f"Parsed {len(segments)} segments")

    translated = source_language is not None and source_language != language
    lang_meta = {
        'source_language': source_language,
        'translated': translated,
    }

    if source_language:
        log(f"Source language: {source_language} (analyzing {'translated' if translated else 'original'} transcript)")

    if not segments:
        return {
            'triggered': False,
            'reason': 'no_timestamps_found',
            'density_score': 0,
            'cue_count': 0,
            **lang_meta,
            'frames': [],
        }

    patterns = load_patterns(language, custom_path=patterns_path)
    cues = detect_deictic_cues(segments, patterns)
    unique_cue_timestamps = len(set(c.timestamp_seconds for c in cues))
    density = calculate_density(cues, segments)
    trigger = should_trigger(cues, segments, density, density_threshold, min_cues)

    log(f"Density: {density:.2f} cues/min, {unique_cue_timestamps} unique timestamps")

    deictic_ts = merge_timestamps(cues)

    return {
        'triggered': trigger,
        'density_score': round(density, 2),
        'cue_count': unique_cue_timestamps,
        'total_pattern_matches': len(cues),
        'cue_categories': summarize_categories(cues),
        **lang_meta,
        'would_extract_frames': len(deictic_ts),
        'candidate_timestamps': [
            {'timestamp': ts_str, 'seconds': ts_sec}
            for ts_sec, ts_str, _ in deictic_ts
        ],
        'frames': [],
    }


def run(
    url: str,
    transcript: str,
    mode: str = 'auto',
    transcript_format: str | None = None,
    output_dir: str | None = None,
    patterns_path: str | None = None,
    language: str = "en",
    source_language: str | None = None,
    density_threshold: float = 0.5,
    min_cues: int = 5,
    verbose: bool = False,
) -> dict:
    """Full visual context extraction pipeline.

    Args:
        url: Video URL (YouTube or any yt-dlp-supported source).
        transcript: Full transcript text in any supported format.
        mode: 'auto' (density-gated) or 'force' (always extract).
        transcript_format: Transcript format override (auto-detected if None).
        output_dir: Where to save extracted frames (temp dir if None).
        patterns_path: Custom deictic patterns JSON file.
        language: Pattern language code (default: 'en').
        source_language: Original language code before translation (e.g., 'ja').
            When set, results include translation metadata.
        density_threshold: Cues per minute for auto-trigger.
        min_cues: Minimum unique cue timestamps for auto-trigger.
        verbose: Print progress to stderr.

    Returns:
        Dict with trigger decision, density metrics, and frame manifest.
    """
    def log(msg: str):
        if verbose:
            print(f"[showntell] {msg}", file=sys.stderr)

    # Step 1: Parse transcript
    resolved_format = None if transcript_format == "auto" else transcript_format
    segments = parse_transcript(transcript, format=resolved_format)
    log(f"Parsed {len(segments)} segments")

    translated = source_language is not None and source_language != language
    lang_meta = {
        'source_language': source_language,
        'translated': translated,
    }

    if source_language:
        log(f"Source language: {source_language} (processing {'translated' if translated else 'original'} transcript)")

    if not segments:
        return {
            'triggered': False,
            'reason': 'no_timestamps_found',
            'density_score': 0,
            'cue_count': 0,
            **lang_meta,
            'frames': [],
        }

    # Step 2: Deictic detection
    patterns = load_patterns(language, custom_path=patterns_path)
    cues = detect_deictic_cues(segments, patterns)
    unique_cue_timestamps = len(set(c.timestamp_seconds for c in cues))
    density = calculate_density(cues, segments)
    log(f"{len(cues)} pattern matches, {unique_cue_timestamps} unique timestamps, density={density:.2f}")

    # Step 3: Trigger decision
    trigger = mode == 'force' or (
        mode == 'auto' and should_trigger(cues, segments, density, density_threshold, min_cues)
    )

    base_result = {
        'density_score': round(density, 2),
        'cue_count': unique_cue_timestamps,
        'total_pattern_matches': len(cues),
        'cue_categories': summarize_categories(cues),
        **lang_meta,
    }

    if not trigger:
        log("Below threshold, skipping extraction")
        return {'triggered': False, 'reason': 'below_threshold', **base_result, 'frames': []}

    # Step 4: Check dependencies
    if not check_tool('yt-dlp'):
        return {'triggered': True, 'error': 'yt-dlp not found on PATH', **base_result, 'frames': []}
    if not check_tool('ffmpeg'):
        return {'triggered': True, 'error': 'ffmpeg not found on PATH', **base_result, 'frames': []}

    # Step 5: Output directory
    if output_dir:
        out_path = Path(output_dir)
    else:
        out_path = Path(tempfile.mkdtemp(prefix='showntell-'))
    out_path.mkdir(parents=True, exist_ok=True)

    # Step 6: Download video
    log("Downloading video at 480p...")
    video_dir = out_path / 'video'
    video_path = download_video(url, video_dir, max_res=480)
    if not video_path:
        return {'triggered': True, 'error': 'video_download_failed', **base_result, 'frames': []}
    log(f"Downloaded: {video_path.name}")

    # Step 7: Scene change detection
    scene_threshold = 0.25 if mode == 'force' else 0.3
    log(f"Scene detection (threshold={scene_threshold})...")
    scene_timestamps = detect_scene_changes(video_path, threshold=scene_threshold)
    log(f"Found {len(scene_timestamps)} scene changes")

    # Step 8: Merge deictic + scene timestamps
    deictic_timestamps = merge_timestamps(cues, window=5.0)
    all_timestamps = merge_all_timestamps(
        deictic_timestamps, scene_timestamps, segments, window=5.0
    )
    log(f"Merged: {len(deictic_timestamps)} deictic + {len(scene_timestamps)} scene → {len(all_timestamps)} unique")

    # Step 9: Fill temporal gaps
    video_duration = get_video_duration(video_path)
    gap_threshold = 90.0 if mode == 'force' else 120.0
    all_timestamps = fill_gaps(
        all_timestamps, segments, video_duration or 0, gap_threshold
    )
    log(f"After gap-fill: {len(all_timestamps)} timestamps")

    # Step 10: Cap frames (auto mode only)
    if mode != 'force':
        MAX_FRAMES = 20
        if len(all_timestamps) > MAX_FRAMES:
            priority = {'deictic': 0, 'both': 0, 'scene': 1, 'gap_fill': 2}
            all_timestamps.sort(key=lambda t: (priority.get(t[3], 3), t[0]))
            all_timestamps = all_timestamps[:MAX_FRAMES]
            all_timestamps.sort(key=lambda t: t[0])
            log(f"Capped to {MAX_FRAMES} frames (auto mode)")

    # Validate timestamps against duration
    if video_duration:
        log(f"Video duration: {format_timestamp(video_duration)}")
        all_timestamps = [t for t in all_timestamps if t[0] < video_duration]

    # Step 11: Extract frames
    log(f"Extracting {len(all_timestamps)} frames...")
    frames_dir = out_path / 'frames'
    extracted = []
    failed_count = 0
    for i, (ts_sec, ts_str, context, source) in enumerate(all_timestamps):
        safe_ts = ts_str.replace(':', '-')
        frame_path = frames_dir / f'frame_{i:03d}_{safe_ts}.jpg'
        if extract_frame_at(video_path, ts_sec, frame_path):
            extracted.append(ExtractedFrame(
                timestamp_str=ts_str,
                timestamp_seconds=ts_sec,
                frame_path=str(frame_path),
                surrounding_transcript=f"[{source}] {context}",
            ))
            log(f"  [{source}] {ts_str}")
        else:
            failed_count += 1
            log(f"  [{source}] {ts_str} FAILED")

    if failed_count:
        log(f"Warning: {failed_count} extractions failed")

    # Step 12: Cleanup video
    try:
        video_path.unlink()
        if video_dir.exists() and not list(video_dir.iterdir()):
            video_dir.rmdir()
    except Exception:
        pass

    # Step 13: Perceptual dedup
    log(f"Deduplicating {len(extracted)} frames...")
    unique_frames = deduplicate_frames(extracted)
    log(f"Kept {len(unique_frames)} unique (removed {len(extracted) - len(unique_frames)} duplicates)")

    deictic_count = sum(1 for f in unique_frames if '[deictic]' in f.surrounding_transcript)
    scene_count = sum(1 for f in unique_frames if '[scene]' in f.surrounding_transcript)
    gap_count = sum(1 for f in unique_frames if '[gap_fill]' in f.surrounding_transcript)

    return {
        'triggered': True,
        **base_result,
        'scene_changes_detected': len(scene_timestamps),
        'frames_extracted': len(extracted),
        'frames_after_dedup': len(unique_frames),
        'frames_by_source': {
            'deictic': deictic_count,
            'scene': scene_count,
            'gap_fill': gap_count,
        },
        'output_dir': str(out_path),
        'frames': [asdict(f) for f in unique_frames],
    }
