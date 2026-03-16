"""Tests for showntell.models — parse_timestamp and format_timestamp."""

from __future__ import annotations

import pytest

from showntell.models import format_timestamp, parse_timestamp


class TestParseTimestamp:
    def test_m_ss_format(self):
        assert parse_timestamp("1:23") == 83.0

    def test_mm_ss_with_leading_zero(self):
        assert parse_timestamp("01:23") == 83.0

    def test_h_mm_ss_format(self):
        assert parse_timestamp("1:23:45") == 5025.0

    def test_hh_mm_ss_with_leading_zero(self):
        assert parse_timestamp("01:23:45") == 5025.0

    def test_srt_comma_milliseconds(self):
        assert parse_timestamp("00:02:16,612") == pytest.approx(136.612)

    def test_vtt_period_milliseconds(self):
        assert parse_timestamp("00:00:22.230") == pytest.approx(22.23)

    def test_zero_timestamp(self):
        assert parse_timestamp("0:00") == 0.0

    def test_zero_timestamp_with_leading_zeros(self):
        assert parse_timestamp("00:00:00,000") == 0.0

    def test_hh_mm_ss_comma_ms_full(self):
        # 1h 2m 3s + 456ms
        assert parse_timestamp("01:02:03,456") == pytest.approx(3723.456)

    def test_hh_mm_ss_period_ms_full(self):
        assert parse_timestamp("01:02:03.456") == pytest.approx(3723.456)

    def test_single_digit_minutes(self):
        # 5 minutes exactly
        assert parse_timestamp("5:00") == 300.0

    def test_three_digit_milliseconds_precision(self):
        # 612 ms = 0.612 seconds
        assert parse_timestamp("00:00:00,612") == pytest.approx(0.612)


class TestFormatTimestamp:
    def test_seconds_only_uses_m_ss(self):
        assert format_timestamp(83.0) == "1:23"

    def test_zero_seconds(self):
        assert format_timestamp(0.0) == "0:00"

    def test_exactly_one_minute(self):
        assert format_timestamp(60.0) == "1:00"

    def test_one_hour_uses_h_mm_ss(self):
        assert format_timestamp(3600.0) == "1:00:00"

    def test_h_mm_ss_with_minutes_and_seconds(self):
        assert format_timestamp(5025.0) == "1:23:45"

    def test_minutes_are_zero_padded(self):
        # 1h 5m 3s — minutes should be "05"
        assert format_timestamp(3903.0) == "1:05:03"

    def test_seconds_are_zero_padded(self):
        assert format_timestamp(65.0) == "1:05"

    def test_fractional_seconds_truncated(self):
        # format_timestamp truncates sub-second precision
        assert format_timestamp(83.9) == "1:23"

    def test_roundtrip_m_ss(self):
        original = "4:07"
        assert format_timestamp(parse_timestamp(original)) == original

    def test_roundtrip_h_mm_ss(self):
        original = "1:23:45"
        assert format_timestamp(parse_timestamp(original)) == original
