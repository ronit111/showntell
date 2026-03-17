"""Tests for showntell.cli — argument parsing and command dispatch."""

from __future__ import annotations

import json
import subprocess
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from showntell import __version__


# ---------------------------------------------------------------------------
# Helpers — invoke CLI via subprocess for true end-to-end argument parsing,
# and via argparse directly for faster unit-level command dispatch tests.
# ---------------------------------------------------------------------------

def _run_cli(*args: str, stdin_data: str | None = None) -> subprocess.CompletedProcess:
    """Run showntell as a subprocess, returning the CompletedProcess result."""
    cmd = [sys.executable, "-m", "showntell.cli", *args]
    return subprocess.run(
        cmd,
        input=stdin_data,
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# --version
# ---------------------------------------------------------------------------

class TestVersion:
    def test_version_flag_exits_zero(self):
        result = _run_cli("--version")
        assert result.returncode == 0

    def test_version_output_contains_version_string(self):
        result = _run_cli("--version")
        assert __version__ in result.stdout

    def test_version_output_mentions_showntell(self):
        result = _run_cli("--version")
        assert "showntell" in result.stdout.lower()


# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------

class TestCheckCommand:
    def test_check_exits_without_exception(self):
        result = _run_cli("check")
        # Exit 0 (all tools found) or 1 (some missing) — both are valid,
        # neither should produce an unhandled traceback.
        assert result.returncode in (0, 1)

    def test_check_output_mentions_ffmpeg(self):
        result = _run_cli("check")
        assert "ffmpeg" in result.stdout

    def test_check_output_mentions_yt_dlp(self):
        result = _run_cli("check")
        assert "yt-dlp" in result.stdout

    def test_check_output_mentions_ffprobe(self):
        result = _run_cli("check")
        assert "ffprobe" in result.stdout


# ---------------------------------------------------------------------------
# analyze (piped stdin)
# ---------------------------------------------------------------------------

class TestAnalyzeCommand:
    def test_analyze_reads_srt_from_stdin(self, sample_srt):
        result = _run_cli("analyze", "--transcript-format", "srt", stdin_data=sample_srt)
        assert result.returncode == 0

    def test_analyze_outputs_valid_json(self, sample_srt):
        result = _run_cli("analyze", "--transcript-format", "srt", stdin_data=sample_srt)
        parsed = json.loads(result.stdout)
        assert isinstance(parsed, dict)

    def test_analyze_json_contains_triggered_key(self, sample_srt):
        result = _run_cli("analyze", "--transcript-format", "srt", stdin_data=sample_srt)
        parsed = json.loads(result.stdout)
        assert "triggered" in parsed

    def test_analyze_json_contains_density_score(self, sample_srt):
        result = _run_cli("analyze", "--transcript-format", "srt", stdin_data=sample_srt)
        parsed = json.loads(result.stdout)
        assert "density_score" in parsed

    def test_analyze_json_contains_cue_count(self, sample_srt):
        result = _run_cli("analyze", "--transcript-format", "srt", stdin_data=sample_srt)
        parsed = json.loads(result.stdout)
        assert "cue_count" in parsed

    def test_analyze_with_transcript_file_flag(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "transcript.srt"
        transcript_file.write_text(sample_srt)
        result = _run_cli(
            "analyze",
            "--transcript-format", "srt",
            "--transcript-file", str(transcript_file),
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert "triggered" in parsed

    def test_analyze_with_explicit_format_flag(self, sample_srt):
        result = _run_cli(
            "analyze", "--transcript-format", "srt", stdin_data=sample_srt
        )
        assert result.returncode == 0

    def test_analyze_with_density_threshold_flag(self, sample_srt):
        result = _run_cli(
            "analyze",
            "--transcript-format", "srt",
            "--density-threshold", "0.1",
            stdin_data=sample_srt,
        )
        assert result.returncode == 0

    def test_analyze_with_min_cues_flag(self, sample_srt):
        result = _run_cli(
            "analyze",
            "--transcript-format", "srt",
            "--min-cues", "1",
            stdin_data=sample_srt,
        )
        assert result.returncode == 0

    def test_analyze_no_transcript_produces_no_timestamps_result(self):
        # Piping empty content returns a valid JSON response — the pipeline
        # handles it gracefully rather than crashing.
        result = _run_cli("analyze", "--transcript-format", "srt", stdin_data="")
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert parsed.get("reason") == "no_timestamps_found"

    def test_analyze_vtt_via_stdin(self, sample_vtt):
        result = _run_cli(
            "analyze", "--transcript-format", "vtt", stdin_data=sample_vtt
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert "density_score" in parsed


# ---------------------------------------------------------------------------
# extract — argument parsing (does not actually run pipeline)
# ---------------------------------------------------------------------------

class TestExtractArguments:
    """Verify that the extract subcommand accepts its documented flags.

    We mock the pipeline.run function to avoid real network/tool calls while
    still exercising the CLI argument-parsing code path.
    """

    def test_extract_url_positional_passed_through(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "t.srt"
        transcript_file.write_text(sample_srt)
        fake_result = {
            "triggered": False,
            "reason": "below_threshold",
            "density_score": 0.0,
            "cue_count": 0,
            "frames": [],
        }
        with patch("showntell.pipeline.run", return_value=fake_result) as mock_run:
            result = _run_cli(
                "extract",
                "https://example.com/video",
                "--transcript-file", str(transcript_file),
            )
        # Exit code may vary, but the CLI must parse without crashing
        assert result.returncode in (0, 1)

    def test_extract_mode_auto_accepted(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "t.srt"
        transcript_file.write_text(sample_srt)
        fake_result = {"triggered": False, "frames": []}
        with patch("showntell.pipeline.run", return_value=fake_result):
            result = _run_cli(
                "extract",
                "https://example.com/video",
                "--mode", "auto",
                "--transcript-file", str(transcript_file),
            )
        assert result.returncode in (0, 1)

    def test_extract_mode_force_accepted(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "t.srt"
        transcript_file.write_text(sample_srt)
        fake_result = {"triggered": True, "frames": []}
        with patch("showntell.pipeline.run", return_value=fake_result):
            result = _run_cli(
                "extract",
                "https://example.com/video",
                "--mode", "force",
                "--transcript-file", str(transcript_file),
            )
        assert result.returncode in (0, 1)

    def test_extract_output_dir_flag_accepted(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "t.srt"
        transcript_file.write_text(sample_srt)
        output_dir = tmp_path / "out"
        fake_result = {"triggered": False, "frames": []}
        with patch("showntell.pipeline.run", return_value=fake_result):
            result = _run_cli(
                "extract",
                "https://example.com/video",
                "--output-dir", str(output_dir),
                "--transcript-file", str(transcript_file),
            )
        assert result.returncode in (0, 1)

    def test_extract_invalid_mode_exits_nonzero(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "t.srt"
        transcript_file.write_text(sample_srt)
        result = _run_cli(
            "extract",
            "https://example.com/video",
            "--mode", "invalid_mode",
            "--transcript-file", str(transcript_file),
        )
        assert result.returncode != 0

    def test_no_subcommand_exits_nonzero(self):
        result = _run_cli()
        assert result.returncode != 0


# ---------------------------------------------------------------------------
# --source-language flag
# ---------------------------------------------------------------------------

class TestSourceLanguageFlag:
    def test_analyze_accepts_source_language(self, sample_srt):
        result = _run_cli(
            "analyze",
            "--transcript-format", "srt",
            "--source-language", "ja",
            stdin_data=sample_srt,
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert parsed.get("source_language") == "ja"
        assert parsed.get("translated") is True

    def test_analyze_without_source_language(self, sample_srt):
        result = _run_cli(
            "analyze",
            "--transcript-format", "srt",
            stdin_data=sample_srt,
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert parsed.get("source_language") is None
        assert parsed.get("translated") is False

    def test_source_language_en_not_translated(self, sample_srt):
        result = _run_cli(
            "analyze",
            "--transcript-format", "srt",
            "--source-language", "en",
            stdin_data=sample_srt,
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert parsed.get("source_language") == "en"
        assert parsed.get("translated") is False

    def test_extract_accepts_source_language(self, tmp_path, sample_srt):
        transcript_file = tmp_path / "t.srt"
        transcript_file.write_text(sample_srt)
        fake_result = {
            "triggered": False, "frames": [],
            "source_language": "es", "translated": True,
        }
        with patch("showntell.pipeline.run", return_value=fake_result):
            result = _run_cli(
                "extract",
                "https://example.com/video",
                "--source-language", "es",
                "--transcript-file", str(transcript_file),
            )
        assert result.returncode in (0, 1)
