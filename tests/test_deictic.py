"""Tests for showntell.deictic — pattern loading, detection, and analysis."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from showntell.deictic import (
    calculate_density,
    detect_deictic_cues,
    load_patterns,
    merge_timestamps,
    should_trigger,
    summarize_categories,
)
from showntell.models import DeicticCue, TimestampedSegment


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_segment(text: str, seconds: float = 0.0) -> TimestampedSegment:
    from showntell.models import format_timestamp
    return TimestampedSegment(
        timestamp_str=format_timestamp(seconds),
        timestamp_seconds=seconds,
        text=text,
    )


def _make_cue(seconds: float, category: str = "explicit_visual") -> DeicticCue:
    from showntell.models import format_timestamp
    return DeicticCue(
        timestamp_str=format_timestamp(seconds),
        timestamp_seconds=seconds,
        pattern_category=category,
        matched_text="as you can see",
        context="as you can see on this slide",
    )


# ---------------------------------------------------------------------------
# load_patterns
# ---------------------------------------------------------------------------

class TestLoadPatterns:
    def test_returns_non_empty_list(self, english_patterns):
        assert len(english_patterns) > 0

    def test_each_entry_is_compiled_pattern_and_category(self, english_patterns):
        for compiled_re, category in english_patterns:
            assert isinstance(compiled_re, re.Pattern)
            assert isinstance(category, str)
            assert category != ""

    def test_all_four_categories_present(self, english_patterns):
        categories = {cat for _, cat in english_patterns}
        assert "explicit_visual" in categories
        assert "transition" in categories
        assert "spatial" in categories
        assert "demonstrative" in categories

    def test_patterns_are_case_insensitive(self, english_patterns):
        for compiled_re, _ in english_patterns:
            assert compiled_re.flags & re.IGNORECASE

    def test_unknown_language_raises_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_patterns("xx_nonexistent")

    def test_custom_path_loaded(self, tmp_path):
        custom = {
            "language": "test",
            "patterns": [
                {"pattern": "\\btest phrase\\b", "category": "custom_cat"},
            ]
        }
        custom_file = tmp_path / "custom.json"
        custom_file.write_text(__import__("json").dumps(custom))
        patterns = load_patterns(custom_path=custom_file)
        assert len(patterns) == 1
        _, category = patterns[0]
        assert category == "custom_cat"


# ---------------------------------------------------------------------------
# detect_deictic_cues
# ---------------------------------------------------------------------------

class TestDetectDeicticCues:
    def test_finds_cues_in_sample_segments(self, sample_segments, english_patterns):
        cues = detect_deictic_cues(sample_segments, english_patterns)
        assert len(cues) > 0

    def test_returns_deictic_cue_objects(self, sample_segments, english_patterns):
        cues = detect_deictic_cues(sample_segments, english_patterns)
        for cue in cues:
            assert isinstance(cue, DeicticCue)

    def test_explicit_visual_category_detected(self, sample_segments, english_patterns):
        cues = detect_deictic_cues(sample_segments, english_patterns)
        categories = {c.pattern_category for c in cues}
        assert "explicit_visual" in categories

    def test_cue_timestamp_matches_source_segment(self, sample_segments, english_patterns):
        segment_timestamps = {s.timestamp_seconds for s in sample_segments}
        cues = detect_deictic_cues(sample_segments, english_patterns)
        for cue in cues:
            assert cue.timestamp_seconds in segment_timestamps

    def test_context_is_substring_of_segment_text(self, sample_segments, english_patterns):
        cues = detect_deictic_cues(sample_segments, english_patterns)
        for cue in cues:
            source_seg = next(
                s for s in sample_segments
                if s.timestamp_seconds == cue.timestamp_seconds
            )
            assert cue.matched_text in source_seg.text

    def test_empty_segments_returns_empty_list(self, english_patterns):
        assert detect_deictic_cues([], english_patterns) == []

    def test_uses_default_english_patterns_when_none(self, sample_segments):
        cues = detect_deictic_cues(sample_segments, patterns=None)
        assert len(cues) > 0

    def test_no_matches_in_plain_text(self, english_patterns):
        segments = [_make_segment("The cat sat on the mat.", 0.0)]
        cues = detect_deictic_cues(segments, english_patterns)
        assert cues == []

    def test_explicit_visual_match_detected(self, english_patterns):
        segments = [_make_segment("As you can see, the graph rises.", 10.0)]
        cues = detect_deictic_cues(segments, english_patterns)
        assert any(c.pattern_category == "explicit_visual" for c in cues)

    def test_transition_category_matched(self, english_patterns):
        segments = [_make_segment("Let's move on to the next slide.", 20.0)]
        cues = detect_deictic_cues(segments, english_patterns)
        assert any(c.pattern_category == "transition" for c in cues)

    def test_spatial_category_matched(self, english_patterns):
        segments = [_make_segment("On the left you can see the inputs.", 30.0)]
        cues = detect_deictic_cues(segments, english_patterns)
        assert any(c.pattern_category == "spatial" for c in cues)

    def test_demonstrative_category_matched(self, english_patterns):
        segments = [_make_segment("These results confirm the hypothesis.", 40.0)]
        cues = detect_deictic_cues(segments, english_patterns)
        assert any(c.pattern_category == "demonstrative" for c in cues)


# ---------------------------------------------------------------------------
# calculate_density
# ---------------------------------------------------------------------------

class TestCalculateDensity:
    def test_returns_zero_for_empty_segments(self):
        assert calculate_density([], []) == 0.0

    def test_returns_zero_when_max_timestamp_is_zero(self):
        segs = [_make_segment("hello", 0.0)]
        cues = [_make_cue(0.0)]
        assert calculate_density(cues, segs) == 0.0

    def test_correct_value_for_known_inputs(self):
        # 1 cue at t=60s (1 minute duration) → density = 1.0 cue/min
        segs = [_make_segment("text a", 0.0), _make_segment("text b", 60.0)]
        cues = [_make_cue(30.0)]
        density = calculate_density(cues, segs)
        assert density == pytest.approx(1.0)

    def test_counts_unique_timestamps_only(self):
        # Two cues at the same timestamp — density should reflect one unique ts
        segs = [_make_segment("a", 0.0), _make_segment("b", 60.0)]
        cues = [_make_cue(30.0), _make_cue(30.0)]
        density = calculate_density(cues, segs)
        assert density == pytest.approx(1.0)

    def test_sample_segments_produces_positive_density(
        self, sample_segments, english_patterns
    ):
        cues = detect_deictic_cues(sample_segments, english_patterns)
        density = calculate_density(cues, sample_segments)
        assert density > 0.0


# ---------------------------------------------------------------------------
# should_trigger
# ---------------------------------------------------------------------------

class TestShouldTrigger:
    def test_returns_true_for_high_density_and_enough_cues(self):
        # 10 unique timestamps over 1 minute → density = 10.0
        segs = [_make_segment(f"seg {i}", float(i * 6)) for i in range(10)]
        cues = [_make_cue(float(i * 6)) for i in range(10)]
        density = calculate_density(cues, segs)
        assert should_trigger(cues, segs, density) is True

    def test_returns_false_below_threshold(self):
        # 1 cue over a long stretch — density will be very low
        segs = [_make_segment(f"seg {i}", float(i * 600)) for i in range(10)]
        cues = [_make_cue(300.0)]
        density = calculate_density(cues, segs)
        assert should_trigger(cues, segs, density) is False

    def test_returns_false_for_empty_inputs(self):
        assert should_trigger([], [], 0.0) is False

    def test_high_coverage_triggers_even_at_low_density(self):
        # 4 cues covering 4 out of 5 segments = 80% coverage, >= 3 unique ts
        segs = [_make_segment(f"seg {i}", float(i)) for i in range(5)]
        cues = [_make_cue(float(i)) for i in range(4)]
        density = calculate_density(cues, segs)
        assert should_trigger(
            cues, segs, density, density_threshold=999.0, min_cues=0
        ) is True

    def test_respects_custom_density_threshold(self):
        segs = [_make_segment(f"s{i}", float(i * 6)) for i in range(10)]
        cues = [_make_cue(float(i * 6)) for i in range(10)]
        density = calculate_density(cues, segs)
        # With a very high threshold it should not trigger via density path
        result = should_trigger(
            cues, segs, density, density_threshold=999.0, min_cues=999
        )
        # coverage = 10/10 = 100% >= 0.4, and unique_ts=10 >= 3 → still triggers
        assert result is True


# ---------------------------------------------------------------------------
# merge_timestamps
# ---------------------------------------------------------------------------

class TestMergeTimestamps:
    def test_empty_cues_returns_empty_list(self):
        assert merge_timestamps([]) == []

    def test_single_cue_returned_as_is(self):
        cues = [_make_cue(10.0)]
        merged = merge_timestamps(cues)
        assert len(merged) == 1
        assert merged[0][0] == 10.0

    def test_cues_within_window_deduplicated(self):
        # Both at 10.0 and 12.0 — within default 5-second window of the first
        cues = [_make_cue(10.0), _make_cue(12.0)]
        merged = merge_timestamps(cues, window=5.0)
        assert len(merged) == 1
        assert merged[0][0] == 10.0

    def test_cues_outside_window_kept_separately(self):
        cues = [_make_cue(10.0), _make_cue(20.0)]
        merged = merge_timestamps(cues, window=5.0)
        assert len(merged) == 2

    def test_keeps_first_occurrence_in_window(self):
        cues = [_make_cue(10.0), _make_cue(11.0), _make_cue(12.0)]
        merged = merge_timestamps(cues, window=5.0)
        assert merged[0][0] == 10.0

    def test_returns_tuples_of_correct_shape(self):
        cues = [_make_cue(5.0)]
        merged = merge_timestamps(cues)
        ts_sec, ts_str, context = merged[0]
        assert isinstance(ts_sec, float)
        assert isinstance(ts_str, str)
        assert isinstance(context, str)

    def test_output_sorted_by_timestamp(self):
        cues = [_make_cue(30.0), _make_cue(10.0), _make_cue(50.0)]
        merged = merge_timestamps(cues, window=1.0)
        times = [t[0] for t in merged]
        assert times == sorted(times)


# ---------------------------------------------------------------------------
# summarize_categories
# ---------------------------------------------------------------------------

class TestSummarizeCategories:
    def test_empty_list_returns_empty_dict(self):
        assert summarize_categories([]) == {}

    def test_counts_single_category(self):
        cues = [_make_cue(0.0, "explicit_visual"), _make_cue(1.0, "explicit_visual")]
        result = summarize_categories(cues)
        assert result == {"explicit_visual": 2}

    def test_counts_multiple_categories(self):
        cues = [
            _make_cue(0.0, "explicit_visual"),
            _make_cue(1.0, "transition"),
            _make_cue(2.0, "explicit_visual"),
        ]
        result = summarize_categories(cues)
        assert result["explicit_visual"] == 2
        assert result["transition"] == 1

    def test_sample_segments_summarizes_correctly(
        self, sample_segments, english_patterns
    ):
        cues = detect_deictic_cues(sample_segments, english_patterns)
        summary = summarize_categories(cues)
        total = sum(summary.values())
        assert total == len(cues)
