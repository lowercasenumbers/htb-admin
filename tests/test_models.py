"""Tests for data models."""

from datetime import datetime, timedelta, timezone

from htb_admin.models.machine import Machine, MachineInstance


class TestMachine:
    """Tests for Machine model."""

    def test_machine_creation(self):
        """Test creating a basic machine."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
        )

        assert machine.id == 1
        assert machine.name == "TestBox"
        assert machine.os == "Linux"
        assert machine.difficulty == "Medium"
        assert machine.points == 30

    def test_machine_with_release_date(self):
        """Test machine with release date."""
        release_time = datetime(2025, 11, 9, 18, 0, 0, tzinfo=timezone.utc)
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            release=release_time,
        )

        assert machine.release == release_time

    def test_is_released_future(self):
        """Test is_released property for future release."""
        future_time = datetime.now(timezone.utc) + timedelta(days=1)
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            release=future_time,
        )

        assert machine.is_released is False

    def test_is_released_past(self):
        """Test is_released property for past release."""
        past_time = datetime.now(timezone.utc) - timedelta(days=1)
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            release=past_time,
        )

        assert machine.is_released is True

    def test_is_released_no_date(self):
        """Test is_released property when no release date."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            release=None,
        )

        assert machine.is_released is False

    def test_is_active_property(self):
        """Test is_active property."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            active=True,
            retired=False,
        )

        assert machine.is_active is True

    def test_is_active_retired(self):
        """Test is_active property for retired machine."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            active=False,
            retired=True,
        )

        assert machine.is_active is False

    def test_difficulty_text_mapping(self):
        """Test that difficultyText maps to difficulty."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Unknown",
            difficultyText="Hard",
            points=40,
        )

        # After post_init, difficulty should be set from difficultyText
        assert machine.difficulty == "Hard"

    def test_user_owns_count_mapping(self):
        """Test that user_owns_count maps to user_owns."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            user_owns=0,
            user_owns_count=1234,
        )

        assert machine.user_owns == 1234

    def test_root_owns_count_mapping(self):
        """Test that root_owns_count maps to root_owns."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            root_owns=0,
            root_owns_count=5678,
        )

        assert machine.root_owns == 5678

    def test_machine_with_extra_fields(self):
        """Test that machine ignores extra fields from API."""
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty="Medium",
            points=30,
            extra_field="should be ignored",
            another_field=123,
        )

        assert machine.id == 1
        # Extra fields should be ignored, not raise errors

    def test_retired_machine(self, retired_machine):
        """Test retired machine fixture."""
        assert retired_machine.retired is True
        assert retired_machine.active is False
        assert retired_machine.is_active is False

    def test_machine_with_none_difficulty(self):
        """Test creating a machine with None difficulty (regression test)."""
        # This was part of the original bug - API can return None difficulty
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty=None,  # Should not crash
            points=30,
        )

        assert machine.id == 1
        assert machine.difficulty is None

    def test_machine_with_int_difficulty(self):
        """Test creating a machine with int difficulty (regression test)."""
        # API sometimes returns numeric difficulty ratings
        machine = Machine(
            id=1,
            name="TestBox",
            os="Linux",
            difficulty=7,  # Int difficulty
            points=30,
        )

        assert machine.id == 1
        assert machine.difficulty == 7
        assert isinstance(machine.difficulty, int)


class TestMachineInstance:
    """Tests for MachineInstance model."""

    def test_instance_creation(self):
        """Test creating a machine instance."""
        instance = MachineInstance(
            id=101,
            machine_id=1,
            machine_name="TestBox",
            ip="10.10.11.123",
        )

        assert instance.id == 101
        assert instance.machine_id == 1
        assert instance.machine_name == "TestBox"
        assert instance.ip == "10.10.11.123"

    def test_instance_with_expires_at(self):
        """Test instance with expiration time."""
        expires = datetime.now(timezone.utc) + timedelta(hours=1)
        instance = MachineInstance(
            id=101,
            machine_id=1,
            machine_name="TestBox",
            ip="10.10.11.123",
            expires_at=expires,
        )

        assert instance.expires_at == expires

    def test_is_expired_future(self):
        """Test is_expired property for future expiration."""
        future_time = datetime.now(timezone.utc) + timedelta(hours=1)
        instance = MachineInstance(
            id=101,
            machine_id=1,
            machine_name="TestBox",
            ip="10.10.11.123",
            expires_at=future_time,
        )

        assert instance.is_expired is False

    def test_is_expired_past(self):
        """Test is_expired property for past expiration."""
        past_time = datetime.now(timezone.utc) - timedelta(hours=1)
        instance = MachineInstance(
            id=101,
            machine_id=1,
            machine_name="TestBox",
            ip="10.10.11.123",
            expires_at=past_time,
        )

        assert instance.is_expired is True

    def test_is_expired_no_expiration(self):
        """Test is_expired when no expiration set."""
        instance = MachineInstance(
            id=101,
            machine_id=1,
            machine_name="TestBox",
            ip="10.10.11.123",
            expires_at=None,
        )

        assert instance.is_expired is False

    def test_instance_with_spawned_at(self):
        """Test instance with spawn time."""
        spawned = datetime.now(timezone.utc)
        instance = MachineInstance(
            id=101,
            machine_id=1,
            machine_name="TestBox",
            ip="10.10.11.123",
            spawned_at=spawned,
        )

        assert instance.spawned_at == spawned
