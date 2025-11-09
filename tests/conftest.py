"""Pytest configuration and fixtures."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, Mock

import pytest

from htb_admin.models.machine import Machine, MachineInstance


@pytest.fixture
def sample_machine():
    """Create a sample machine for testing."""
    return Machine(
        id=1,
        name="TestBox",
        os="Linux",
        difficulty="Medium",
        points=30,
        release=datetime.now(timezone.utc) + timedelta(hours=2),
        active=True,
        retired=False,
    )


@pytest.fixture
def released_machine():
    """Create a machine that has already been released."""
    return Machine(
        id=2,
        name="ReleasedBox",
        os="Windows",
        difficulty="Easy",
        points=20,
        release=datetime.now(timezone.utc) - timedelta(days=7),
        active=True,
        retired=False,
    )


@pytest.fixture
def unreleased_machine():
    """Create a machine that hasn't been released yet."""
    return Machine(
        id=3,
        name="UnreleasedBox",
        os="Linux",
        difficulty="Hard",
        points=40,
        release=datetime.now(timezone.utc) + timedelta(days=2),
        active=True,
        retired=False,
    )


@pytest.fixture
def retired_machine():
    """Create a retired machine."""
    return Machine(
        id=4,
        name="RetiredBox",
        os="Linux",
        difficulty="Insane",
        points=50,
        release=datetime.now(timezone.utc) - timedelta(days=365),
        retired_date=datetime.now(timezone.utc) - timedelta(days=30),
        active=False,
        retired=True,
    )


@pytest.fixture
def sample_instance():
    """Create a sample machine instance."""
    return MachineInstance(
        id=101,
        machine_id=1,
        machine_name="TestBox",
        ip="10.10.11.123",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )


@pytest.fixture
def mock_htb_client():
    """Create a mock HTB API client."""
    client = MagicMock()

    # Mock context manager
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=False)

    return client


@pytest.fixture
def future_time():
    """Get a datetime 10 seconds in the future."""
    return datetime.now(timezone.utc) + timedelta(seconds=10)


@pytest.fixture
def past_time():
    """Get a datetime 10 seconds in the past."""
    return datetime.now(timezone.utc) - timedelta(seconds=10)
