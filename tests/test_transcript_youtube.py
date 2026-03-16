"""Tests for showntell.transcript.youtube_json."""

from __future__ import annotations

import json

import pytest

from showntell.transcript.youtube_json import parse_youtube_json


class TestParseYouTubeJSON:
    def test_parses_sample_successfully(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        assert len(segments) > 0

    def test_correct_segment_count(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        assert len(segments) == 6

    def test_first_segment_timestamp_seconds(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        assert segments[0].timestamp_seconds == pytest.approx(0.0)

    def test_float_seconds_converted_correctly(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        assert segments[1].timestamp_seconds == pytest.approx(4.2)

    def test_last_segment_timestamp_seconds(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        assert segments[-1].timestamp_seconds == pytest.approx(29.0)

    def test_timestamp_str_is_formatted(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        # format_timestamp produces M:SS or H:MM:SS — no raw floats
        assert ":" in segments[0].timestamp_str

    def test_first_segment_text_content(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        assert "Welcome" in segments[0].text

    def test_empty_array_returns_empty_list(self):
        assert parse_youtube_json("[]") == []

    def test_empty_string_returns_empty_list(self):
        assert parse_youtube_json("") == []

    def test_invalid_json_returns_empty_list(self):
        assert parse_youtube_json("{not valid json}}") == []

    def test_non_list_json_returns_empty_list(self):
        payload = json.dumps({"text": "hello", "start": 0.0})
        assert parse_youtube_json(payload) == []

    def test_entry_missing_start_skipped(self):
        payload = json.dumps([{"text": "hello"}])
        assert parse_youtube_json(payload) == []

    def test_entry_missing_text_skipped(self):
        payload = json.dumps([{"start": 0.0, "duration": 1.0}])
        assert parse_youtube_json(payload) == []

    def test_entry_with_empty_text_skipped(self):
        payload = json.dumps([{"text": "   ", "start": 0.0, "duration": 1.0}])
        assert parse_youtube_json(payload) == []

    def test_segments_ordered_by_start_time(self, sample_youtube_json):
        segments = parse_youtube_json(sample_youtube_json)
        timestamps = [s.timestamp_seconds for s in segments]
        assert timestamps == sorted(timestamps)
