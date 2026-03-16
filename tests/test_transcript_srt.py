"""Tests for showntell.transcript.srt."""

from __future__ import annotations

import pytest

from showntell.transcript.srt import parse_srt


class TestParseSRT:
    def test_parses_sample_successfully(self, sample_srt):
        segments = parse_srt(sample_srt)
        assert len(segments) > 0

    def test_correct_segment_count(self, sample_srt):
        segments = parse_srt(sample_srt)
        assert len(segments) == 6

    def test_first_segment_timestamp_seconds(self, sample_srt):
        segments = parse_srt(sample_srt)
        assert segments[0].timestamp_seconds == 0.0

    def test_second_segment_timestamp_seconds(self, sample_srt):
        segments = parse_srt(sample_srt)
        assert segments[1].timestamp_seconds == pytest.approx(4.2)

    def test_last_segment_timestamp_seconds(self, sample_srt):
        segments = parse_srt(sample_srt)
        assert segments[-1].timestamp_seconds == pytest.approx(29.0)

    def test_timestamp_str_preserves_srt_format(self, sample_srt):
        segments = parse_srt(sample_srt)
        # SRT start timestamp includes comma and milliseconds
        assert segments[1].timestamp_str == "00:00:04,200"

    def test_first_segment_text_content(self, sample_srt):
        segments = parse_srt(sample_srt)
        assert "Welcome" in segments[0].text

    def test_html_tags_stripped(self):
        srt_with_tags = (
            "1\n"
            "00:00:01,000 --> 00:00:03,000\n"
            "<i>This is italic</i> and <b>bold</b> text.\n"
        )
        segments = parse_srt(srt_with_tags)
        assert len(segments) == 1
        assert "<i>" not in segments[0].text
        assert "<b>" not in segments[0].text
        assert "This is italic" in segments[0].text
        assert "bold" in segments[0].text

    def test_multiline_cue_collapsed_to_single_text(self):
        srt_multiline = (
            "1\n"
            "00:00:01,000 --> 00:00:03,000\n"
            "First line of cue.\n"
            "Second line of cue.\n"
        )
        segments = parse_srt(srt_multiline)
        assert len(segments) == 1
        assert "First line of cue." in segments[0].text
        assert "Second line of cue." in segments[0].text
        # Joined with a space, not a newline
        assert "\n" not in segments[0].text

    def test_empty_string_returns_empty_list(self):
        assert parse_srt("") == []

    def test_whitespace_only_returns_empty_list(self):
        assert parse_srt("   \n\n  ") == []

    def test_block_without_timing_line_skipped(self):
        srt_no_timing = "Just some text without any timing information here.\n"
        assert parse_srt(srt_no_timing) == []

    def test_segments_ordered_by_timestamp(self, sample_srt):
        segments = parse_srt(sample_srt)
        timestamps = [s.timestamp_seconds for s in segments]
        assert timestamps == sorted(timestamps)

    def test_font_tag_stripped(self):
        srt_font = (
            "1\n"
            '00:00:01,000 --> 00:00:03,000\n'
            '<font color="#ffffff">Colored text</font>\n'
        )
        segments = parse_srt(srt_font)
        assert len(segments) == 1
        assert "<font" not in segments[0].text
        assert "Colored text" in segments[0].text
