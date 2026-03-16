"""Tests for showntell.transcript auto-detection and parse() dispatcher."""

from __future__ import annotations

import json

import pytest

from showntell.transcript import auto_detect, parse


class TestAutoDetect:
    def test_detects_vtt_by_webvtt_header(self, sample_vtt):
        assert auto_detect(sample_vtt) == "vtt"

    def test_detects_srt_by_content(self, sample_srt):
        assert auto_detect(sample_srt) == "srt"

    def test_detects_defuddle_by_bold_timestamp(self, sample_defuddle):
        assert auto_detect(sample_defuddle) == "defuddle"

    def test_detects_youtube_json_by_content(self, sample_youtube_json):
        assert auto_detect(sample_youtube_json) == "youtube_json"

    def test_detects_whisper_json_by_content(self, sample_whisper_json):
        assert auto_detect(sample_whisper_json) == "whisper_json"

    def test_extension_srt_overrides_content_probe(self, sample_srt):
        result = auto_detect(sample_srt, file_path="transcript.srt")
        assert result == "srt"

    def test_extension_vtt_overrides_content_probe(self, sample_vtt):
        result = auto_detect(sample_vtt, file_path="captions.vtt")
        assert result == "vtt"

    def test_json_extension_falls_through_to_content_probe(self, sample_youtube_json):
        # .json extension alone is not enough — content probe differentiates subtypes
        result = auto_detect(sample_youtube_json, file_path="transcript.json")
        assert result == "youtube_json"

    def test_json_extension_whisper_detected_by_content(self, sample_whisper_json):
        result = auto_detect(sample_whisper_json, file_path="output.json")
        assert result == "whisper_json"

    def test_no_extension_uses_content_probe_for_vtt(self, sample_vtt):
        result = auto_detect(sample_vtt, file_path=None)
        assert result == "vtt"


class TestParseDispatcher:
    def test_parse_srt_explicit_format(self, sample_srt):
        segments = parse(sample_srt, format="srt")
        assert len(segments) == 6

    def test_parse_vtt_explicit_format(self, sample_vtt):
        segments = parse(sample_vtt, format="vtt")
        assert len(segments) == 6

    def test_parse_defuddle_explicit_format(self, sample_defuddle):
        segments = parse(sample_defuddle, format="defuddle")
        assert len(segments) == 6

    def test_parse_youtube_json_explicit_format(self, sample_youtube_json):
        segments = parse(sample_youtube_json, format="youtube_json")
        assert len(segments) == 6

    def test_parse_whisper_json_explicit_format(self, sample_whisper_json):
        segments = parse(sample_whisper_json, format="whisper_json")
        assert len(segments) == 6

    def test_parse_auto_detects_srt(self, sample_srt):
        segments = parse(sample_srt)
        assert len(segments) == 6

    def test_parse_auto_detects_vtt(self, sample_vtt):
        segments = parse(sample_vtt)
        assert len(segments) == 6

    def test_parse_auto_detects_youtube_json(self, sample_youtube_json):
        segments = parse(sample_youtube_json)
        assert len(segments) == 6

    def test_parse_auto_detects_whisper_json(self, sample_whisper_json):
        segments = parse(sample_whisper_json)
        assert len(segments) == 6

    def test_parse_empty_string_returns_empty_list(self):
        assert parse("") == []

    def test_parse_whitespace_only_returns_empty_list(self):
        assert parse("   \n  ") == []

    def test_parse_unknown_format_raises_value_error(self, sample_srt):
        with pytest.raises(ValueError, match="Unknown transcript format"):
            parse(sample_srt, format="invalid_format")

    def test_parse_file_path_hint_guides_detection(self, sample_srt):
        segments = parse(sample_srt, file_path="subtitles.srt")
        assert len(segments) == 6

    def test_parse_returns_timestamped_segment_objects(self, sample_srt):
        from showntell.models import TimestampedSegment
        segments = parse(sample_srt)
        assert all(isinstance(s, TimestampedSegment) for s in segments)
