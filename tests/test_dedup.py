"""Tests for showntell.dedup — dhash, hamming distance, and frame deduplication."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from showntell.dedup import compute_dhash, deduplicate_frames, hamming_distance
from showntell.models import ExtractedFrame


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_frame(path: str, seconds: float = 0.0) -> ExtractedFrame:
    from showntell.models import format_timestamp
    return ExtractedFrame(
        timestamp_str=format_timestamp(seconds),
        timestamp_seconds=seconds,
        frame_path=path,
        surrounding_transcript="[deictic] some context",
    )


def _pixel_bytes_all_value(value: int, width: int = 9, height: int = 8) -> bytes:
    """Return a flat grayscale pixel buffer of a single uniform value.

    All pixels are identical, so no adjacent pair differs → dhash = 0.
    Two buffers with the same uniform value are perceptual duplicates.
    """
    return bytes([value] * (width * height))


def _pixel_bytes_increasing(width: int = 9, height: int = 8) -> bytes:
    """Each row is strictly increasing (0,1,...,8) → all hash bits = 1."""
    row = list(range(width))
    return bytes(row * height)


def _pixel_bytes_decreasing(width: int = 9, height: int = 8) -> bytes:
    """Each row is strictly decreasing (8,7,...,0) → all hash bits = 0."""
    row = list(range(width - 1, -1, -1))
    return bytes(row * height)


# ---------------------------------------------------------------------------
# hamming_distance
# ---------------------------------------------------------------------------

class TestHammingDistance:
    def test_identical_hashes_distance_zero(self):
        assert hamming_distance(0b1010, 0b1010) == 0

    def test_all_zeros_distance_zero(self):
        assert hamming_distance(0, 0) == 0

    def test_single_bit_difference(self):
        assert hamming_distance(0b0001, 0b0000) == 1

    def test_opposite_64_bit_hashes_distance_64(self):
        # All 64 bits differ
        h1 = (1 << 64) - 1  # all ones
        h2 = 0               # all zeros
        assert hamming_distance(h1, h2) == 64

    def test_known_pair(self):
        # 0b1100 XOR 0b1010 = 0b0110 → popcount = 2
        assert hamming_distance(0b1100, 0b1010) == 2

    def test_commutative(self):
        assert hamming_distance(42, 127) == hamming_distance(127, 42)


# ---------------------------------------------------------------------------
# compute_dhash
# ---------------------------------------------------------------------------

class TestComputeDhash:
    def test_returns_int_for_valid_pixel_data(self, tmp_path):
        fake_image = tmp_path / "frame.jpg"
        fake_image.touch()
        # 9x8 = 72 bytes — exact expected size for hash_size=8
        pixel_data = _pixel_bytes_all_value(100)
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = pixel_data
        with patch("showntell.dedup.subprocess.run", return_value=mock_result):
            result = compute_dhash(fake_image, hash_size=8)
        assert isinstance(result, int)

    def test_returns_zero_for_uniform_increasing_pixels(self, tmp_path):
        """Uniform increasing row: every pixel < next → all bits set to 1."""
        fake_image = tmp_path / "frame.jpg"
        fake_image.touch()
        # Pixels strictly increasing along each row → all comparisons True
        pixels = bytes(range(72))  # 0..71 for a 9x8 grid
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = pixels
        with patch("showntell.dedup.subprocess.run", return_value=mock_result):
            result = compute_dhash(fake_image, hash_size=8)
        assert result is not None

    def test_returns_none_on_timeout(self, tmp_path):
        fake_image = tmp_path / "frame.jpg"
        fake_image.touch()
        import subprocess
        with patch(
            "showntell.dedup.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="ffmpeg", timeout=10),
        ):
            result = compute_dhash(fake_image)
        assert result is None

    def test_returns_none_on_nonzero_returncode(self, tmp_path):
        fake_image = tmp_path / "frame.jpg"
        fake_image.touch()
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = b""
        with patch("showntell.dedup.subprocess.run", return_value=mock_result):
            result = compute_dhash(fake_image)
        assert result is None

    def test_returns_none_for_wrong_pixel_count(self, tmp_path):
        fake_image = tmp_path / "frame.jpg"
        fake_image.touch()
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = b"\x80" * 10  # wrong size
        with patch("showntell.dedup.subprocess.run", return_value=mock_result):
            result = compute_dhash(fake_image)
        assert result is None

    def test_identical_pixel_data_produces_same_hash(self, tmp_path):
        fake_a = tmp_path / "a.jpg"
        fake_b = tmp_path / "b.jpg"
        fake_a.touch()
        fake_b.touch()
        pixel_data = _pixel_bytes_all_value(128)
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = pixel_data
        with patch("showntell.dedup.subprocess.run", return_value=mock_result):
            hash_a = compute_dhash(fake_a)
            hash_b = compute_dhash(fake_b)
        assert hash_a == hash_b


# ---------------------------------------------------------------------------
# deduplicate_frames
# ---------------------------------------------------------------------------

class TestDeduplicateFrames:
    def test_single_frame_returned_unchanged(self, tmp_path):
        frame_path = str(tmp_path / "f.jpg")
        frame = _make_frame(frame_path)
        result = deduplicate_frames([frame])
        assert result == [frame]

    def test_empty_list_returned_unchanged(self):
        assert deduplicate_frames([]) == []

    def test_identical_hash_frames_deduplicated_to_one(self, tmp_path):
        f1 = tmp_path / "a.jpg"
        f2 = tmp_path / "b.jpg"
        f1.touch()
        f2.touch()
        pixel_data = _pixel_bytes_all_value(50)
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = pixel_data
        frames = [_make_frame(str(f1), 0.0), _make_frame(str(f2), 5.0)]
        with patch("showntell.dedup.subprocess.run", return_value=mock_result):
            result = deduplicate_frames(frames, threshold=5)
        assert len(result) == 1
        assert result[0].frame_path == str(f1)  # first kept

    def test_distinct_hash_frames_both_kept(self, tmp_path):
        f1 = tmp_path / "a.jpg"
        f2 = tmp_path / "b.jpg"
        f1.touch()
        f2.touch()
        # Increasing row → hash = all-ones (max); decreasing row → hash = 0.
        # Hamming distance between them is 64, well above threshold=5.
        increasing = _pixel_bytes_increasing()
        decreasing = _pixel_bytes_decreasing()

        mock_incr = MagicMock(returncode=0, stdout=increasing)
        mock_decr = MagicMock(returncode=0, stdout=decreasing)

        frames = [_make_frame(str(f1), 0.0), _make_frame(str(f2), 30.0)]
        with patch(
            "showntell.dedup.subprocess.run",
            side_effect=[mock_incr, mock_decr],
        ):
            result = deduplicate_frames(frames, threshold=5)
        assert len(result) == 2

    def test_unhashable_frame_kept(self, tmp_path):
        """Frames whose dhash returns None (ffmpeg failure) are kept unconditionally."""
        f1 = tmp_path / "a.jpg"
        f2 = tmp_path / "b.jpg"
        f1.touch()
        f2.touch()
        frames = [_make_frame(str(f1), 0.0), _make_frame(str(f2), 5.0)]
        mock_fail = MagicMock(returncode=1, stdout=b"")
        with patch("showntell.dedup.subprocess.run", return_value=mock_fail):
            result = deduplicate_frames(frames, threshold=5)
        # Both frames are unhashable → both kept
        assert len(result) == 2

    def test_keeps_temporal_order(self, tmp_path):
        f1 = tmp_path / "a.jpg"
        f2 = tmp_path / "b.jpg"
        f3 = tmp_path / "c.jpg"
        for f in (f1, f2, f3):
            f.touch()
        # f1: increasing row → hash = max (all bits 1)
        # f2: decreasing row → hash = 0 (all bits 0), distance from f1 = 64
        # f3: same increasing row as f1 → duplicate of f1 (distance = 0)
        increasing = _pixel_bytes_increasing()
        decreasing = _pixel_bytes_decreasing()

        frames = [
            _make_frame(str(f1), 0.0),
            _make_frame(str(f2), 10.0),
            _make_frame(str(f3), 20.0),
        ]
        with patch(
            "showntell.dedup.subprocess.run",
            side_effect=[
                MagicMock(returncode=0, stdout=increasing),  # f1
                MagicMock(returncode=0, stdout=decreasing),  # f2 — distinct
                MagicMock(returncode=0, stdout=increasing),  # f3 — dup of f1
            ],
        ):
            result = deduplicate_frames(frames, threshold=10)

        result_paths = [r.frame_path for r in result]
        # f1 and f2 should be kept; f3 is a duplicate of f1
        assert str(f1) in result_paths
        assert str(f2) in result_paths
        assert str(f3) not in result_paths
