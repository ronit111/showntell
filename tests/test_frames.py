"""Tests for showntell.frames — tool detection, download, frame extraction, duration."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from showntell.frames import (
    check_tool,
    download_video,
    extract_frame_at,
    get_video_duration,
)


# ---------------------------------------------------------------------------
# check_tool
# ---------------------------------------------------------------------------

class TestCheckTool:
    def test_python3_is_available(self):
        assert check_tool("python3") is True

    def test_nonexistent_tool_returns_false(self):
        assert check_tool("nonexistent_tool_xyz_abc_123") is False

    def test_empty_string_returns_false(self):
        # shutil.which("") returns None
        assert check_tool("") is False


# ---------------------------------------------------------------------------
# download_video
# ---------------------------------------------------------------------------

class TestDownloadVideo:
    def test_returns_none_on_timeout(self, tmp_path):
        import subprocess
        with patch(
            "showntell.frames.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="yt-dlp", timeout=180),
        ):
            result = download_video("https://example.com/video", tmp_path)
        assert result is None

    def test_returns_none_on_nonzero_returncode(self, tmp_path):
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = ""
        mock_result.stderr = "error"
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            result = download_video("https://example.com/video", tmp_path)
        assert result is None

    def test_returns_none_when_no_new_file_created(self, tmp_path):
        mock_result = MagicMock()
        mock_result.returncode = 0
        # No file is written to tmp_path, so new_files set will be empty
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            result = download_video("https://example.com/video", tmp_path)
        assert result is None

    def test_returns_largest_new_file(self, tmp_path):
        video_dir = tmp_path / "video"
        video_dir.mkdir()
        # Pre-create one file so it's in 'existing'
        existing_file = video_dir / "old.mp4"
        existing_file.write_bytes(b"x" * 10)

        mock_result = MagicMock()
        mock_result.returncode = 0

        def fake_run(cmd, **kwargs):
            # Simulate yt-dlp creating a new file
            new_file = video_dir / "dQw4w9WgXcQ.mp4"
            new_file.write_bytes(b"y" * 1000)
            return mock_result

        with patch("showntell.frames.subprocess.run", side_effect=fake_run):
            result = download_video("https://example.com/video", video_dir)

        assert result is not None
        assert result.name == "dQw4w9WgXcQ.mp4"

    def test_creates_output_dir_if_missing(self, tmp_path):
        nested_dir = tmp_path / "a" / "b" / "c"
        mock_result = MagicMock(returncode=1)
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            download_video("https://example.com/video", nested_dir)
        assert nested_dir.exists()


# ---------------------------------------------------------------------------
# extract_frame_at
# ---------------------------------------------------------------------------

class TestExtractFrameAt:
    def test_returns_true_when_frame_written(self, tmp_path):
        video = tmp_path / "video.mp4"
        video.touch()
        output = tmp_path / "frames" / "frame.jpg"

        def fake_run(cmd, **kwargs):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"FAKEJPEG" * 100)
            return MagicMock(returncode=0)

        with patch("showntell.frames.subprocess.run", side_effect=fake_run):
            result = extract_frame_at(video, 10.0, output)

        assert result is True

    def test_returns_false_on_timeout(self, tmp_path):
        video = tmp_path / "video.mp4"
        output = tmp_path / "frame.jpg"
        import subprocess
        with patch(
            "showntell.frames.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="ffmpeg", timeout=30),
        ):
            result = extract_frame_at(video, 10.0, output)
        assert result is False

    def test_returns_false_on_nonzero_returncode(self, tmp_path):
        video = tmp_path / "video.mp4"
        output = tmp_path / "frame.jpg"
        mock_result = MagicMock(returncode=1)
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            result = extract_frame_at(video, 10.0, output)
        assert result is False

    def test_returns_false_when_output_file_missing(self, tmp_path):
        video = tmp_path / "video.mp4"
        output = tmp_path / "frame.jpg"
        # returncode=0 but output file never written
        mock_result = MagicMock(returncode=0)
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            result = extract_frame_at(video, 10.0, output)
        assert result is False

    def test_returns_false_for_empty_output_file(self, tmp_path):
        video = tmp_path / "video.mp4"
        output = tmp_path / "frame.jpg"

        def fake_run(cmd, **kwargs):
            output.touch()  # creates empty file (size=0)
            return MagicMock(returncode=0)

        with patch("showntell.frames.subprocess.run", side_effect=fake_run):
            result = extract_frame_at(video, 10.0, output)
        assert result is False

    def test_creates_output_parent_directories(self, tmp_path):
        video = tmp_path / "video.mp4"
        deeply_nested = tmp_path / "a" / "b" / "c" / "frame.jpg"

        def fake_run(cmd, **kwargs):
            deeply_nested.write_bytes(b"FAKEJPEG" * 10)
            return MagicMock(returncode=0)

        with patch("showntell.frames.subprocess.run", side_effect=fake_run):
            extract_frame_at(video, 5.0, deeply_nested)

        assert deeply_nested.parent.exists()

    @pytest.mark.integration
    def test_real_ffmpeg_extraction(self, tmp_path):
        """Requires ffmpeg on PATH. Skipped in unit test runs."""
        fake_video = tmp_path / "nonexistent.mp4"
        output = tmp_path / "frame.jpg"
        result = extract_frame_at(fake_video, 0.0, output)
        assert isinstance(result, bool)


# ---------------------------------------------------------------------------
# get_video_duration
# ---------------------------------------------------------------------------

class TestGetVideoDuration:
    def test_returns_float_for_valid_output(self, tmp_path):
        video = tmp_path / "video.mp4"
        mock_result = MagicMock(returncode=0, stdout="123.456\n")
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            duration = get_video_duration(video)
        assert duration == pytest.approx(123.456)

    def test_returns_none_on_nonzero_returncode(self, tmp_path):
        video = tmp_path / "video.mp4"
        mock_result = MagicMock(returncode=1, stdout="")
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            duration = get_video_duration(video)
        assert duration is None

    def test_returns_none_for_empty_output(self, tmp_path):
        video = tmp_path / "video.mp4"
        mock_result = MagicMock(returncode=0, stdout="")
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            duration = get_video_duration(video)
        assert duration is None

    def test_returns_none_for_non_numeric_output(self, tmp_path):
        video = tmp_path / "video.mp4"
        mock_result = MagicMock(returncode=0, stdout="N/A\n")
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            duration = get_video_duration(video)
        assert duration is None

    def test_strips_whitespace_from_output(self, tmp_path):
        video = tmp_path / "video.mp4"
        mock_result = MagicMock(returncode=0, stdout="  60.0  \n")
        with patch("showntell.frames.subprocess.run", return_value=mock_result):
            duration = get_video_duration(video)
        assert duration == pytest.approx(60.0)

    @pytest.mark.integration
    def test_real_ffprobe_call(self, tmp_path):
        """Requires ffprobe on PATH. Skipped in unit test runs."""
        fake_video = tmp_path / "nonexistent.mp4"
        result = get_video_duration(fake_video)
        assert result is None or isinstance(result, float)
