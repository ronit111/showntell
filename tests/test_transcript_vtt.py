"""Tests for showntell.transcript.vtt."""

from __future__ import annotations

import pytest

from showntell.transcript.vtt import parse_vtt


class TestParseVTT:
    def test_parses_sample_successfully(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert len(segments) > 0

    def test_correct_segment_count(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert len(segments) == 6

    def test_webvtt_header_handled(self, sample_vtt):
        # Header must not produce a spurious segment
        segments = parse_vtt(sample_vtt)
        for seg in segments:
            assert "WEBVTT" not in seg.text

    def test_first_segment_timestamp_seconds(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert segments[0].timestamp_seconds == 0.0

    def test_second_segment_timestamp_seconds(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert segments[1].timestamp_seconds == pytest.approx(4.2)

    def test_last_segment_timestamp_seconds(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert segments[-1].timestamp_seconds == pytest.approx(29.0)

    def test_period_milliseconds_parsed_correctly(self, sample_vtt):
        # VTT uses HH:MM:SS.mmm — confirm 22.23 seconds is correct
        segments = parse_vtt(sample_vtt)
        assert segments[3].timestamp_seconds == pytest.approx(16.1)

    def test_timestamp_str_uses_period_separator(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert "." in segments[1].timestamp_str
        assert "," not in segments[1].timestamp_str

    def test_first_segment_text_content(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        assert "Welcome" in segments[0].text

    def test_optional_cue_id_handled(self):
        vtt_with_ids = (
            "WEBVTT\n\n"
            "intro\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "Cue with a named identifier.\n"
        )
        segments = parse_vtt(vtt_with_ids)
        assert len(segments) == 1
        assert "Cue with a named identifier." in segments[0].text

    def test_cue_without_id_handled(self):
        vtt_no_id = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "Cue without an identifier.\n"
        )
        segments = parse_vtt(vtt_no_id)
        assert len(segments) == 1

    def test_inline_tags_stripped(self):
        vtt_tags = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "<c>Caption text</c> with <i>markup</i>.\n"
        )
        segments = parse_vtt(vtt_tags)
        assert len(segments) == 1
        assert "<c>" not in segments[0].text
        assert "<i>" not in segments[0].text
        assert "Caption text" in segments[0].text

    def test_empty_string_returns_empty_list(self):
        assert parse_vtt("") == []

    def test_whitespace_only_returns_empty_list(self):
        assert parse_vtt("   \n\n  ") == []

    def test_segments_ordered_by_timestamp(self, sample_vtt):
        segments = parse_vtt(sample_vtt)
        timestamps = [s.timestamp_seconds for s in segments]
        assert timestamps == sorted(timestamps)
