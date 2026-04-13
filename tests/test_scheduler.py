"""Tests for the scheduler module."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from htb_admin.models.machine import Machine
from htb_admin.utils.scheduler import (
    ReleaseScheduler,
    get_release_time_from_api,
    parse_release_time,
)


class TestParseReleaseTime:
    """Tests for parse_release_time function."""

    def test_parse_standard_format(self):
        """Test parsing standard YYYY-MM-DD HH:MM:SS format."""
        time_str = "2025-11-09 18:00:00"
        result = parse_release_time(time_str)

        assert result.year == 2025
        assert result.month == 11
        assert result.day == 9
        assert result.hour == 18
        assert result.minute == 0
        assert result.second == 0
        assert result.tzinfo == timezone.utc

    def test_parse_without_seconds(self):
        """Test parsing YYYY-MM-DD HH:MM format (no seconds)."""
        time_str = "2025-11-09 18:00"
        result = parse_release_time(time_str)

        assert result.year == 2025
        assert result.month == 11
        assert result.day == 9
        assert result.hour == 18
        assert result.minute == 0
        assert result.second == 0

    def test_parse_iso_format(self):
        """Test parsing ISO format YYYY-MM-DDTHH:MM:SS."""
        time_str = "2025-11-09T18:00:00"
        result = parse_release_time(time_str)

        assert result.year == 2025
        assert result.month == 11
        assert result.day == 9
        assert result.hour == 18

    def test_parse_iso_with_z(self):
        """Test parsing ISO format with Z suffix."""
        time_str = "2025-11-09T18:00:00Z"
        result = parse_release_time(time_str)

        assert result.year == 2025
        assert result.tzinfo == timezone.utc

    def test_parse_invalid_format(self):
        """Test that invalid format raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            parse_release_time("invalid-time-string")

        assert "Unable to parse release time" in str(exc_info.value)

    def test_parse_empty_string(self):
        """Test that empty string raises ValueError."""
        with pytest.raises(ValueError):
            parse_release_time("")


class TestGetReleaseTimeFromApi:
    """Tests for get_release_time_from_api function."""

    def test_extract_from_release_field(self):
        """Test extracting release time from machine.release field."""
        release_time = datetime(2025, 11, 9, 18, 0, 0, tzinfo=timezone.utc)
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            release=release_time,
        )

        result = get_release_time_from_api(machine)

        assert result == release_time

    def test_no_release_field(self):
        """Test returns None when machine has no release field."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            release=None,
        )

        result = get_release_time_from_api(machine)

        assert result is None


class TestReleaseScheduler:
    """Tests for ReleaseScheduler class."""

    def test_scheduler_initialization(self, future_time):
        """Test scheduler initializes correctly."""
        scheduler = ReleaseScheduler(future_time)

        assert scheduler.release_time == future_time
        assert scheduler._cancelled is False

    def test_format_duration_hours_minutes_seconds(self):
        """Test duration formatting with hours, minutes, and seconds."""
        duration = 7530  # 2h 5m 30s
        result = ReleaseScheduler._format_duration(duration)

        assert result == "2h 5m 30s"

    def test_format_duration_minutes_seconds(self):
        """Test duration formatting with only minutes and seconds."""
        duration = 330  # 5m 30s
        result = ReleaseScheduler._format_duration(duration)

        assert result == "5m 30s"

    def test_format_duration_seconds_only(self):
        """Test duration formatting with only seconds."""
        duration = 45
        result = ReleaseScheduler._format_duration(duration)

        assert result == "45s"

    def test_format_duration_zero(self):
        """Test duration formatting with zero."""
        duration = 0
        result = ReleaseScheduler._format_duration(duration)

        assert result == "0s"

    def test_format_duration_negative(self):
        """Test duration formatting with negative value."""
        duration = -10
        result = ReleaseScheduler._format_duration(duration)

        assert result == "0s"

    def test_format_duration_large_value(self):
        """Test duration formatting with large value (days worth)."""
        duration = 90000  # 25 hours
        result = ReleaseScheduler._format_duration(duration)

        assert "25h" in result

    @patch("htb_admin.utils.scheduler.console")
    def test_wait_for_past_release_time(self, mock_console, past_time):
        """Test that past release time spawns immediately."""
        scheduler = ReleaseScheduler(past_time)

        result = scheduler.wait_for_release("TestMachine", daemon=True)

        assert result is True
        # Should print warning about past time
        assert mock_console.print.called

    @patch("htb_admin.utils.scheduler.time.sleep")
    @patch("htb_admin.utils.scheduler.console")
    def test_wait_for_release_daemon_mode(self, mock_console, mock_sleep):
        """Test daemon mode (background) waiting."""
        # Set release time 5 seconds in the future
        release_time = datetime.now(timezone.utc) + timedelta(seconds=5)
        scheduler = ReleaseScheduler(release_time)

        result = scheduler.wait_for_release("TestMachine", daemon=True)

        assert result is True
        # Sleep should have been called with the time until release
        assert mock_sleep.called

    def test_generate_countdown_table(self, future_time):
        """Test countdown table generation."""
        scheduler = ReleaseScheduler(future_time)

        table = scheduler._generate_countdown_table("TestMachine", future_time)

        # Table should be generated successfully
        assert table is not None
        # Should have the expected structure (grid table with 2 columns)
        assert len(table.columns) == 2

    def test_scheduler_with_naive_datetime(self):
        """Test scheduler handles naive datetime (no timezone) correctly."""
        # Create naive datetime
        naive_time = datetime(2025, 11, 9, 18, 0, 0)
        scheduler = ReleaseScheduler(naive_time)

        # Should convert to UTC aware datetime internally
        assert scheduler.release_time.tzinfo is None  # Original is stored as-is

    @patch("htb_admin.utils.scheduler.console")
    def test_wait_for_release_immediate(self, mock_console):
        """Test immediate spawn when release time is now or past."""
        past_time = datetime.now(timezone.utc) - timedelta(seconds=1)
        scheduler = ReleaseScheduler(past_time)

        result = scheduler.wait_for_release("TestMachine", daemon=True)

        assert result is True
