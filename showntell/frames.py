"""Video download and frame extraction via yt-dlp and ffmpeg."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def check_tool(name: str) -> bool:
    """Return True if a CLI tool is available on PATH."""
    return shutil.which(name) is not None


def download_video(
    url: str, output_dir: Path, max_res: int = 480
) -> Path | None:
    """Download video-only stream at low resolution using yt-dlp.

    Skips audio since we only need frames. Falls back to combined
    format if video-only isn't available.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    existing = set(output_dir.iterdir())

    format_str = (
        f'bestvideo[height<={max_res}][ext=mp4]/'
        f'bestvideo[height<={max_res}]/'
        f'best[height<={max_res}]/best'
    )

    cmd = [
        'yt-dlp',
        '-o', str(output_dir / '%(id)s.%(ext)s'),
        '--format', format_str,
        '--retries', '3',
        '--no-playlist',
        '--no-mtime',
        url,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return None
    if result.returncode != 0:
        return None

    new_files = set(output_dir.iterdir()) - existing
    if not new_files:
        return None

    return max(new_files, key=lambda p: p.stat().st_size)


def get_video_duration(video_path: Path) -> float | None:
    """Get video duration in seconds using ffprobe."""
    result = subprocess.run([
        'ffprobe', '-v', 'quiet',
        '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        str(video_path),
    ], capture_output=True, text=True)

    if result.returncode != 0 or not result.stdout.strip():
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def extract_frame_at(
    video_path: Path, timestamp: float, output_path: Path
) -> bool:
    """Extract a single frame at a specific timestamp using ffmpeg -ss.

    Uses input-seeking (-ss before -i) for speed. Falls back gracefully
    if timestamp exceeds video duration.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        result = subprocess.run([
            'ffmpeg',
            '-ss', str(timestamp),
            '-i', str(video_path),
            '-frames:v', '1',
            '-q:v', '2',
            '-y',
            str(output_path),
        ], capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        return False

    return (
        result.returncode == 0
        and output_path.exists()
        and output_path.stat().st_size > 0
    )
