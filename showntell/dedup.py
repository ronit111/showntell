"""Perceptual frame deduplication using difference hashing (dhash).

Computes dhash via ffmpeg raw pixel output — zero external Python
dependencies. Two frames with hamming distance below threshold are
considered duplicates (same slide held for multiple timestamps).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from showntell.models import ExtractedFrame


def compute_dhash(image_path: Path, hash_size: int = 8) -> int | None:
    """Compute difference hash using ffmpeg raw pixel output.

    Resizes to (hash_size+1) x hash_size grayscale, compares adjacent
    horizontal pixels. Returns a 64-bit integer hash.
    """
    width = hash_size + 1
    height = hash_size

    try:
        result = subprocess.run([
            'ffmpeg',
            '-i', str(image_path),
            '-vf', f'scale={width}:{height},format=gray',
            '-f', 'rawvideo',
            '-pix_fmt', 'gray',
            'pipe:1',
        ], capture_output=True, timeout=10)
    except subprocess.TimeoutExpired:
        return None

    expected_size = width * height
    if result.returncode != 0 or len(result.stdout) != expected_size:
        return None

    pixels = list(result.stdout)
    hash_val = 0
    for row in range(height):
        for col in range(hash_size):
            offset = row * width + col
            if pixels[offset] < pixels[offset + 1]:
                hash_val |= 1 << (row * hash_size + col)

    return hash_val


def hamming_distance(h1: int, h2: int) -> int:
    """Count differing bits between two hashes."""
    return bin(h1 ^ h2).count('1')


def deduplicate_frames(
    frames: list[ExtractedFrame], threshold: int = 5
) -> list[ExtractedFrame]:
    """Remove perceptually similar frames using dhash.

    Frames with hamming distance below threshold are considered duplicates.
    Keeps the first occurrence in temporal order.
    """
    if len(frames) <= 1:
        return frames

    hashes = [compute_dhash(Path(f.frame_path)) for f in frames]

    unique: list[ExtractedFrame] = []
    unique_hashes: list[int | None] = []

    for i, frame in enumerate(frames):
        if hashes[i] is None:
            unique.append(frame)
            unique_hashes.append(None)
            continue

        is_dup = False
        for uh in unique_hashes:
            if uh is not None and hamming_distance(hashes[i], uh) < threshold:
                is_dup = True
                break

        if not is_dup:
            unique.append(frame)
            unique_hashes.append(hashes[i])

    return unique
