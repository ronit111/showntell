"""Tests for showntell.transcript.whisper_json."""

from __future__ import annotations

import json

import pytest

from showntell.transcript.whisper_json import parse_whisper_json


class TestParseWhisperJSON:
    def test_parses_sample_successfully(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert len(segments) > 0

    def test_correct_segment_count(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert len(segments) == 6

    def test_first_segment_timestamp_seconds(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert segments[0].timestamp_seconds == pytest.approx(0.0)

    def test_second_segment_timestamp_seconds(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert segments[1].timestamp_seconds == pytest.approx(4.2)

    def test_last_segment_timestamp_seconds(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert segments[-1].timestamp_seconds == pytest.approx(29.0)

    def test_timestamp_str_is_formatted(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert ":" in segments[0].timestamp_str

    def test_first_segment_text_content(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        assert "Welcome" in segments[0].text

    def test_bare_array_handled(self):
        """Whisper segments array without the outer envelope dict is accepted."""
        bare = json.dumps([
            {"id": 0, "start": 0.0, "end": 5.0, "text": "Hello from bare array."},
            {"id": 1, "start": 5.0, "end": 10.0, "text": "Second segment."},
        ])
        segments = parse_whisper_json(bare)
        assert len(segments) == 2
        assert segments[0].text == "Hello from bare array."

    def test_bare_array_timestamp_seconds(self):
        bare = json.dumps([
            {"id": 0, "start": 7.5, "end": 12.0, "text": "Mid-point segment."},
        ])
        segments = parse_whisper_json(bare)
        assert segments[0].timestamp_seconds == pytest.approx(7.5)

    def test_full_envelope_segments_extracted(self, sample_whisper_json):
        # The sample is a full envelope with a top-level "text" and "segments" key
        data = json.loads(sample_whisper_json)
        assert "segments" in data
        segments = parse_whisper_json(sample_whisper_json)
        assert len(segments) == len(data["segments"])

    def test_empty_string_returns_empty_list(self):
        assert parse_whisper_json("") == []

    def test_invalid_json_returns_empty_list(self):
        assert parse_whisper_json("{ bad json") == []

    def test_dict_without_segments_key_returns_empty_list(self):
        payload = json.dumps({"text": "full text only", "language": "en"})
        assert parse_whisper_json(payload) == []

    def test_entry_missing_text_skipped(self):
        bare = json.dumps([{"id": 0, "start": 0.0, "end": 5.0}])
        assert parse_whisper_json(bare) == []

    def test_entry_with_empty_text_skipped(self):
        bare = json.dumps([{"id": 0, "start": 0.0, "end": 5.0, "text": "  "}])
        assert parse_whisper_json(bare) == []

    def test_segments_ordered_by_start_time(self, sample_whisper_json):
        segments = parse_whisper_json(sample_whisper_json)
        timestamps = [s.timestamp_seconds for s in segments]
        assert timestamps == sorted(timestamps)
