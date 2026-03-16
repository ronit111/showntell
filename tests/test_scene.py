"""Tests for showntell.scene — timestamp merging, context lookup, gap filling, scene detection."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from showntell.models import TimestampedSegment, format_timestamp
from showntell.scene import (
    detect_scene_changes,
    fill_gaps,
    find_nearest_context,
    merge_all_timestamps,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_segment(text: str, seconds: float) -> TimestampedSegment:
    return TimestampedSegment(
        timestamp_str=format_timestamp(seconds),
        timestamp_seconds=seconds,
        text=text,
    )


def _deictic_ts(seconds: float, context: str = "ctx") -> tuple:
    return (seconds, format_timestamp(seconds), context)


# ---------------------------------------------------------------------------
# merge_all_timestamps
# ---------------------------------------------------------------------------

class TestMergeAllTimestamps:
    def test_deictic_timestamps_included(self):
        segs = [_make_segment("text", 0.0)]
        deictic = [_deictic_ts(10.0)]
        result = merge_all_timestamps(deictic, [], segs)
        ts_seconds = [t[0] for t in result]
        assert 10.0 in ts_seconds

    def test_scene_timestamps_included(self):
        segs = [_make_segment("text", 0.0)]
        result = merge_all_timestamps([], [30.0], segs)
        ts_seconds = [t[0] for t in result]
        assert 30.0 in ts_seconds

    def test_scene_timestamp_deduplicated_within_window(self):
        segs = [_make_segment("text", 0.0)]
        deictic = [_deictic_ts(10.0)]
        scene = [12.0]  # within 5-second window of 10.0
        result = merge_all_timestamps(deictic, scene, segs, window=5.0)
        assert len(result) == 1

    def test_scene_timestamp_outside_window_kept(self):
        segs = [_make_segment("text", 0.0)]
        deictic = [_deictic_ts(10.0)]
        scene = [20.0]  # outside window
        result = merge_all_timestamps(deictic, scene, segs, window=5.0)
        assert len(result) == 2

    def test_deictic_source_label(self):
        segs = [_make_segment("text", 0.0)]
        deictic = [_deictic_ts(10.0)]
        result = merge_all_timestamps(deictic, [], segs)
        assert result[0][3] == "deictic"

    def test_scene_source_label(self):
        segs = [_make_segment("text", 0.0)]
        result = merge_all_timestamps([], [30.0], segs)
        assert result[0][3] == "scene"

    def test_result_sorted_by_timestamp(self):
        segs = [_make_segment("text", 0.0)]
        deictic = [_deictic_ts(50.0), _deictic_ts(10.0)]
        result = merge_all_timestamps(deictic, [30.0], segs)
        times = [t[0] for t in result]
        assert times == sorted(times)

    def test_empty_inputs_returns_empty_list(self):
        result = merge_all_timestamps([], [], [])
        assert result == []


# ---------------------------------------------------------------------------
# find_nearest_context
# ---------------------------------------------------------------------------

class TestFindNearestContext:
    def test_returns_closest_segment_text(self):
        segs = [
            _make_segment("Early segment.", 0.0),
            _make_segment("Middle segment.", 30.0),
            _make_segment("Late segment.", 60.0),
        ]
        context = find_nearest_context(28.0, segs)
        assert "Middle segment." in context

    def test_returns_empty_string_for_empty_segments(self):
        assert find_nearest_context(10.0, []) == ""

    def test_truncates_at_120_characters(self):
        long_text = "X" * 200
        segs = [_make_segment(long_text, 0.0)]
        context = find_nearest_context(0.0, segs)
        assert len(context) <= 120

    def test_exact_match_returns_that_segment(self):
        segs = [
            _make_segment("Segment A.", 10.0),
            _make_segment("Segment B.", 20.0),
        ]
        context = find_nearest_context(20.0, segs)
        assert "Segment B." in context

    def test_single_segment_always_returned(self):
        segs = [_make_segment("Only one.", 999.0)]
        context = find_nearest_context(0.0, segs)
        assert "Only one." in context


# ---------------------------------------------------------------------------
# fill_gaps
# ---------------------------------------------------------------------------

class TestFillGaps:
    def _make_ts_entry(self, seconds: float) -> tuple:
        ts_str = format_timestamp(seconds)
        return (seconds, ts_str, "context", "deictic")

    def test_inserts_midpoint_for_large_gap(self):
        entries = [self._make_ts_entry(0.0), self._make_ts_entry(300.0)]
        segs = [_make_segment("text", 0.0)]
        result = fill_gaps(entries, segs, video_duration=300.0, gap_threshold=90.0)
        times = sorted(t[0] for t in result)
        # Midpoint at 150.0 should be inserted
        assert any(abs(t - 150.0) < 1.0 for t in times)

    def test_no_insertion_when_gap_below_threshold(self):
        entries = [self._make_ts_entry(0.0), self._make_ts_entry(80.0)]
        segs = [_make_segment("text", 0.0)]
        result = fill_gaps(entries, segs, video_duration=80.0, gap_threshold=90.0)
        assert len(result) == 2

    def test_gap_fill_source_label(self):
        entries = [self._make_ts_entry(0.0), self._make_ts_entry(300.0)]
        segs = [_make_segment("text", 0.0)]
        result = fill_gaps(entries, segs, video_duration=300.0, gap_threshold=90.0)
        sources = [t[3] for t in result]
        assert "gap_fill" in sources

    def test_fill_at_end_of_video(self):
        entries = [self._make_ts_entry(0.0)]
        segs = [_make_segment("text", 0.0)]
        # Video is 300s long, last timestamp at 0 — gap of 300s at the end
        result = fill_gaps(entries, segs, video_duration=300.0, gap_threshold=90.0)
        assert len(result) > 1

    def test_empty_timestamps_returned_unchanged(self):
        segs = [_make_segment("text", 0.0)]
        result = fill_gaps([], segs, video_duration=300.0)
        assert result == []

    def test_zero_video_duration_returned_unchanged(self):
        entries = [self._make_ts_entry(10.0)]
        segs = [_make_segment("text", 10.0)]
        result = fill_gaps(entries, segs, video_duration=0)
        assert len(result) == 1

    def test_result_sorted_by_timestamp(self):
        entries = [self._make_ts_entry(0.0), self._make_ts_entry(300.0)]
        segs = [_make_segment("text", 150.0)]
        result = fill_gaps(entries, segs, video_duration=300.0, gap_threshold=90.0)
        times = [t[0] for t in result]
        assert times == sorted(times)


# ---------------------------------------------------------------------------
# detect_scene_changes
# ---------------------------------------------------------------------------

class TestDetectSceneChanges:
    def _fake_stderr_with_pts(self, timestamps: list[float]) -> str:
        lines = []
        for ts in timestamps:
            lines.append(
                f"[Parsed_showinfo @ 0x...] n:0 pts:12345 pts_time:{ts} ..."
            )
        return "\n".join(lines)

    def test_returns_empty_list_on_timeout(self, tmp_path):
        dummy_video = tmp_path / "video.mp4"
        dummy_video.touch()
        with patch("showntell.scene.subprocess.run") as mock_run:
            import subprocess
            mock_run.side_effect = subprocess.TimeoutExpired(cmd="ffmpeg", timeout=120)
            result = detect_scene_changes(dummy_video)
        assert result == []

    def test_extracts_pts_time_from_stderr(self, tmp_path):
        dummy_video = tmp_path / "video.mp4"
        dummy_video.touch()
        fake_stderr = self._fake_stderr_with_pts([5.0, 15.0, 30.0])
        mock_result = MagicMock()
        mock_result.stderr = fake_stderr
        mock_result.stdout = ""
        with patch("showntell.scene.subprocess.run", return_value=mock_result):
            timestamps = detect_scene_changes(dummy_video)
        assert timestamps == [5.0, 15.0, 30.0]

    def test_skips_zero_timestamp(self, tmp_path):
        dummy_video = tmp_path / "video.mp4"
        dummy_video.touch()
        fake_stderr = self._fake_stderr_with_pts([0.0, 5.0, 10.0])
        mock_result = MagicMock()
        mock_result.stderr = fake_stderr
        mock_result.stdout = ""
        with patch("showntell.scene.subprocess.run", return_value=mock_result):
            timestamps = detect_scene_changes(dummy_video)
        assert 0.0 not in timestamps

    def test_caps_to_max_scenes(self, tmp_path):
        dummy_video = tmp_path / "video.mp4"
        dummy_video.touch()
        many_ts = [float(i) for i in range(1, 200)]
        fake_stderr = self._fake_stderr_with_pts(many_ts)
        mock_result = MagicMock()
        mock_result.stderr = fake_stderr
        mock_result.stdout = ""
        with patch("showntell.scene.subprocess.run", return_value=mock_result):
            timestamps = detect_scene_changes(dummy_video, max_scenes=50)
        assert len(timestamps) == 50

    def test_empty_stderr_returns_empty_list(self, tmp_path):
        dummy_video = tmp_path / "video.mp4"
        dummy_video.touch()
        mock_result = MagicMock()
        mock_result.stderr = ""
        mock_result.stdout = ""
        with patch("showntell.scene.subprocess.run", return_value=mock_result):
            result = detect_scene_changes(dummy_video)
        assert result == []

    @pytest.mark.integration
    def test_real_ffmpeg_call(self, tmp_path):
        """Requires ffmpeg on PATH. Skipped in unit test runs."""
        dummy_video = tmp_path / "nonexistent.mp4"
        result = detect_scene_changes(dummy_video)
        assert isinstance(result, list)
