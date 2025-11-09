"""Tests for formatting utilities."""


from htb_admin.models.machine import Machine
from htb_admin.utils.formatters import (
    format_difficulty_text,
    get_difficulty_color,
)


class TestGetDifficultyColor:
    """Tests for get_difficulty_color function."""

    def test_easy_difficulty(self):
        """Test color for easy difficulty."""
        assert get_difficulty_color("easy") == "green"
        assert get_difficulty_color("Easy") == "green"
        assert get_difficulty_color("EASY") == "green"

    def test_medium_difficulty(self):
        """Test color for medium difficulty."""
        assert get_difficulty_color("medium") == "yellow"
        assert get_difficulty_color("Medium") == "yellow"

    def test_hard_difficulty(self):
        """Test color for hard difficulty."""
        assert get_difficulty_color("hard") == "red"
        assert get_difficulty_color("Hard") == "red"

    def test_insane_difficulty(self):
        """Test color for insane difficulty."""
        assert get_difficulty_color("insane") == "magenta"
        assert get_difficulty_color("Insane") == "magenta"

    def test_unknown_difficulty_string(self):
        """Test color for unknown difficulty string."""
        assert get_difficulty_color("unknown") == "white"
        assert get_difficulty_color("foo") == "white"

    def test_none_difficulty(self):
        """Test color for None difficulty (regression test for bug)."""
        # This was the original bug - should not raise AttributeError
        assert get_difficulty_color(None) == "white"

    def test_int_difficulty(self):
        """Test color for integer difficulty."""
        # API can return int difficulty ratings
        assert get_difficulty_color(5) == "white"
        assert get_difficulty_color(10) == "white"

    def test_numeric_string_difficulty(self):
        """Test color for numeric string difficulty."""
        assert get_difficulty_color("5") == "white"
        assert get_difficulty_color("10") == "white"


class TestFormatDifficultyText:
    """Tests for format_difficulty_text function."""

    def test_string_difficulty(self):
        """Test formatting string difficulty."""
        assert format_difficulty_text("easy") == "Easy"
        assert format_difficulty_text("medium") == "Medium"
        assert format_difficulty_text("HARD") == "Hard"

    def test_none_difficulty(self):
        """Test formatting None difficulty (regression test for bug)."""
        # This was the original bug - should not raise AttributeError
        assert format_difficulty_text(None) == "Unknown"

    def test_int_difficulty(self):
        """Test formatting integer difficulty."""
        assert format_difficulty_text(5) == "5"
        assert format_difficulty_text(10) == "10"
        assert format_difficulty_text(0) == "0"

    def test_empty_string_difficulty(self):
        """Test formatting empty string difficulty."""
        # Empty string should return empty string capitalized (still empty)
        result = format_difficulty_text("")
        assert result == ""


class TestMachineFormattingEdgeCases:
    """Tests for formatting machines with edge case data."""

    def test_machine_with_none_difficulty_can_be_formatted(self):
        """Test that a machine with None difficulty doesn't crash formatters."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty=None,  # This should not crash
            points=30,
        )

        # These operations should not raise AttributeError
        color = get_difficulty_color(machine.difficulty)
        text = format_difficulty_text(machine.difficulty)

        assert color == "white"
        assert text == "Unknown"

    def test_machine_with_int_difficulty_can_be_formatted(self):
        """Test that a machine with int difficulty can be formatted."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty=7,  # API sometimes returns int ratings
            points=30,
        )

        # These operations should not raise AttributeError
        color = get_difficulty_color(machine.difficulty)
        text = format_difficulty_text(machine.difficulty)

        assert color == "white"
        assert text == "7"

    def test_machine_with_string_difficulty_normal_case(self):
        """Test normal case with string difficulty."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
        )

        color = get_difficulty_color(machine.difficulty)
        text = format_difficulty_text(machine.difficulty)

        assert color == "yellow"
        assert text == "Medium"
