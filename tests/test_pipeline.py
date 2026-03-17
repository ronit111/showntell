"""Tests for showntell.pipeline — source_language metadata propagation."""

from __future__ import annotations

import pytest

from showntell.pipeline import analyze


class TestSourceLanguageMetadata:
    def test_includes_source_language_when_set(self, sample_srt):
        result = analyze(
            transcript=sample_srt,
            transcript_format="srt",
            source_language="ja",
        )
        assert result["source_language"] == "ja"
        assert result["translated"] is True

    def test_source_language_none_by_default(self, sample_srt):
        result = analyze(
            transcript=sample_srt,
            transcript_format="srt",
        )
        assert result["source_language"] is None
        assert result["translated"] is False

    def test_same_as_pattern_language_not_translated(self, sample_srt):
        result = analyze(
            transcript=sample_srt,
            transcript_format="srt",
            source_language="en",
            language="en",
        )
        assert result["source_language"] == "en"
        assert result["translated"] is False

    def test_empty_transcript_includes_source_language(self):
        result = analyze(
            transcript="",
            source_language="fr",
        )
        assert result["source_language"] == "fr"
        assert result["translated"] is True
        assert result["reason"] == "no_timestamps_found"

    def test_does_not_affect_detection(self, sample_srt):
        result_without = analyze(transcript=sample_srt, transcript_format="srt")
        result_with = analyze(
            transcript=sample_srt, transcript_format="srt", source_language="ja"
        )
        assert result_without["density_score"] == result_with["density_score"]
        assert result_without["cue_count"] == result_with["cue_count"]
