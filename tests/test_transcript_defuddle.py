"""Tests for showntell.transcript.defuddle."""

from __future__ import annotations

import pytest

from showntell.transcript.defuddle import parse_defuddle


class TestParseDefuddle:
    def test_parses_sample_successfully(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        assert len(segments) > 0

    def test_correct_segment_count(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        # The sample file has 6 timestamp markers
        assert len(segments) == 6

    def test_first_segment_timestamp_str(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        assert segments[0].timestamp_str == "0:00"

    def test_first_segment_timestamp_seconds(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        assert segments[0].timestamp_seconds == 0.0

    def test_second_segment_timestamp_seconds(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        assert segments[1].timestamp_seconds == 4.0

    def test_last_segment_timestamp_seconds(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        assert segments[-1].timestamp_seconds == 29.0

    def test_segment_text_is_non_empty(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        for segment in segments:
            assert segment.text.strip() != ""

    def test_first_segment_text_content(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        assert "Welcome" in segments[0].text

    def test_empty_string_returns_empty_list(self):
        assert parse_defuddle("") == []

    def test_whitespace_only_returns_empty_list(self):
        assert parse_defuddle("   \n\t  ") == []

    def test_no_timestamps_returns_empty_list(self):
        plain_text = "This is some text without any timestamp markers at all."
        assert parse_defuddle(plain_text) == []

    def test_h_mm_ss_timestamp_parsed(self):
        text = "**1:02:03** · Some content here that continues until the end."
        segments = parse_defuddle(text)
        assert len(segments) == 1
        assert segments[0].timestamp_seconds == pytest.approx(3723.0)

    def test_segments_ordered_by_appearance(self, sample_defuddle):
        segments = parse_defuddle(sample_defuddle)
        timestamps = [s.timestamp_seconds for s in segments]
        assert timestamps == sorted(timestamps)
