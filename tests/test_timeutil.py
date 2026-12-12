"""Tests for qqzone_spectator.timeutil."""
from __future__ import annotations

import pytest

from qqzone_spectator.timeutil import parse_datetime_string


class TestParseDatetimeString:
    def test_unix_timestamp_string(self):
        assert parse_datetime_string("1704067200") == 1704067200

    def test_short_digit_string_raises(self):
        with pytest.raises(ValueError):
            parse_datetime_string("123456789")

    def test_iso_datetime_with_timezone(self):
        result = parse_datetime_string("2024-01-01T00:00:00+00:00")
        assert result == 1704067200

    def test_iso_datetime_with_z(self):
        result = parse_datetime_string("2024-01-01T00:00:00Z")
        assert result == 1704067200

    def test_iso_date_assumes_utc(self):
        result = parse_datetime_string("2024-01-01")
        assert result == 1704067200

    def test_iso_datetime_with_space(self):
        result = parse_datetime_string("2024-01-01 00:00:00")
        assert result == 1704067200

    def test_empty_string_raises(self):
        with pytest.raises(ValueError, match="empty"):
            parse_datetime_string("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValueError, match="empty"):
            parse_datetime_string("   ")

    def test_negative_timestamp_raises(self):
        with pytest.raises(ValueError):
            parse_datetime_string("-1")

    def test_zero_timestamp_raises(self):
        with pytest.raises(ValueError, match="invalid"):
            parse_datetime_string("0000000000")

    def test_invalid_string_raises(self):
        with pytest.raises(ValueError, match="cannot parse"):
            parse_datetime_string("not-a-date")

    def test_strips_whitespace(self):
        result = parse_datetime_string("  1704067200  ")
        assert result == 1704067200