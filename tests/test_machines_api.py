"""Tests for machine API endpoints."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from htb_admin.api.machines import MachineAPI


class TestMachineAPI:
    """Tests for MachineAPI class."""

    def test_init(self, mock_htb_client):
        """Test MachineAPI initialization."""
        api = MachineAPI(mock_htb_client)

        assert api.client == mock_htb_client

    def test_search_machine_found(self, mock_htb_client, sample_machine):
        """Test searching for a machine that exists."""
        # Mock the API response
        mock_htb_client.get.return_value = {
            "info": {
                "id": 1,
                "name": "TestBox",
                "os": "Linux",
                "difficulty": "Medium",
                "points": 30,
            }
        }

        api = MachineAPI(mock_htb_client)
        result = api.search_machine("TestBox")

        assert result is not None
        assert result.name == "TestBox"
        assert result.id == 1

    def test_search_machine_not_found(self, mock_htb_client):
        """Test searching for a machine that doesn't exist."""
        # Mock the API to raise exception for all endpoints
        mock_htb_client.get.side_effect = Exception("Not found")

        api = MachineAPI(mock_htb_client)
        result = api.search_machine("NonExistentBox")

        assert result is None

    def test_search_machine_case_insensitive(self, mock_htb_client):
        """Test that search is case-insensitive."""
        mock_htb_client.get.return_value = {
            "info": {
                "id": 1,
                "name": "TestBox",
                "os": "Linux",
                "difficulty": "Medium",
                "points": 30,
            }
        }

        api = MachineAPI(mock_htb_client)

        # Should work with different cases
        result_lower = api.search_machine("testbox")
        result_upper = api.search_machine("TESTBOX")

        assert result_lower is not None
        assert result_upper is not None

    def test_get_unreleased_machine_found(self, mock_htb_client):
        """Test getting unreleased machine when one exists."""
        future_release = datetime.now(timezone.utc) + timedelta(days=2)

        # First call: /machine/paginated returns highest known ID
        # Subsequent calls: /machine/profile/{id} probes return the unreleased machine
        mock_htb_client.get.side_effect = [
            {"data": [{"id": 600}]},
            {
                "info": {
                    "id": 603,
                    "name": "UnreleasedBox",
                    "os": "Linux",
                    "difficulty": "Hard",
                    "points": 40,
                    "release": future_release.isoformat(),
                }
            },
        ]

        api = MachineAPI(mock_htb_client)
        result = api.get_unreleased_machine()

        assert result is not None
        assert result.name == "UnreleasedBox"

    def test_get_unreleased_machine_not_found(self, mock_htb_client):
        """Test getting unreleased machine when none exist."""
        # Mock all endpoints to fail
        mock_htb_client.get.side_effect = Exception("Not found")

        api = MachineAPI(mock_htb_client)
        result = api.get_unreleased_machine()

        assert result is None

    def test_list_machines(self, mock_htb_client):
        """Test listing machines."""
        mock_htb_client.get.return_value = [
            {
                "id": 1,
                "name": "Box1",
                "os": "Linux",
                "difficulty": "Easy",
                "points": 20,
            },
            {
                "id": 2,
                "name": "Box2",
                "os": "Windows",
                "difficulty": "Medium",
                "points": 30,
            },
        ]

        api = MachineAPI(mock_htb_client)
        result = api.list_machines(active=True)

        assert len(result) == 2
        assert result[0].name == "Box1"
        assert result[1].name == "Box2"

    def test_get_active_machines(self, mock_htb_client):
        """Test getting active machine instances."""
        mock_htb_client.get.return_value = {
            "info": {
                "id": 1,
                "name": "TestBox",
                "ip": "10.10.11.123",
                "expires_at": "2025-11-09 20:00:00",
            }
        }

        api = MachineAPI(mock_htb_client)
        result = api.get_active_machines()

        assert len(result) == 1
        assert result[0].machine_name == "TestBox"
        assert result[0].ip == "10.10.11.123"

    def test_get_active_machines_empty(self, mock_htb_client):
        """Test getting active machines when none exist."""
        mock_htb_client.get.return_value = {"info": None}

        api = MachineAPI(mock_htb_client)
        result = api.get_active_machines()

        assert len(result) == 0

    def test_get_active_machines_null_ip(self, mock_htb_client):
        """Test handling null IP (machine still spawning)."""
        mock_htb_client.get.return_value = {
            "info": {
                "id": 1,
                "name": "TestBox",
                "ip": None,  # Still spawning
            }
        }

        api = MachineAPI(mock_htb_client)
        result = api.get_active_machines()

        assert len(result) == 1
        assert result[0].ip == ""  # Should convert None to empty string

    @patch("time.sleep")
    def test_spawn_machine_success(self, mock_sleep, mock_htb_client):
        """Test successful machine spawn."""
        # Mock spawn response
        mock_htb_client.post.return_value = {"message": "Machine spawned"}

        # Mock active machines response (after spawn)
        # Note: the API uses "id" for machine_id in active instances
        mock_htb_client.get.return_value = {
            "info": {
                "id": 1,  # This becomes machine_id
                "name": "TestBox",
                "ip": "10.10.11.123",
            }
        }

        api = MachineAPI(mock_htb_client)
        result = api.spawn_machine(1, max_retries=3, retry_delay=0.1)

        assert result.ip == "10.10.11.123"
        assert result.machine_id == 1  # Should match the "id" from API

    @patch("time.sleep")
    def test_spawn_machine_retry_until_ip(self, mock_sleep, mock_htb_client):
        """Test spawn retries until IP is available."""
        mock_htb_client.post.return_value = {"message": "Machine spawned"}

        # First call: still spawning (isSpawning=True suppresses profile fallback);
        # second call: spawning finished with an IP.
        mock_htb_client.get.side_effect = [
            {"info": {"id": 1, "name": "TestBox", "ip": None, "isSpawning": True}},
            {"info": {"id": 1, "name": "TestBox", "ip": "10.10.11.123", "isSpawning": False}},
        ]

        api = MachineAPI(mock_htb_client)
        result = api.spawn_machine(1, max_retries=5, retry_delay=0.1)

        assert result.ip == "10.10.11.123"
        assert result.machine_id == 1
        # Should have slept once (after first attempt)
        assert mock_sleep.called

    def test_stop_machine(self, mock_htb_client):
        """Test stopping a machine."""
        mock_htb_client.post.return_value = {"message": "Machine stopped"}

        api = MachineAPI(mock_htb_client)
        result = api.stop_machine(1)

        assert result is True
        mock_htb_client.post.assert_called_once_with("/vm/terminate", json={"machine_id": 1})

    def test_reset_machine(self, mock_htb_client):
        """Test resetting a machine."""
        mock_htb_client.post.return_value = {"message": "Machine reset"}

        api = MachineAPI(mock_htb_client)
        result = api.reset_machine(1)

        assert result is True
        mock_htb_client.post.assert_called_once_with("/vm/reset", json={"machine_id": 1})

    def test_submit_flag_correct(self, mock_htb_client):
        """Test submitting a correct flag."""
        mock_htb_client.post.return_value = {"success": True}

        api = MachineAPI(mock_htb_client)
        result = api.submit_flag(1, "abc123def456", difficulty=7)

        assert result is True

    def test_submit_flag_incorrect(self, mock_htb_client):
        """Test submitting an incorrect flag."""
        mock_htb_client.post.return_value = {"success": False}

        api = MachineAPI(mock_htb_client)
        result = api.submit_flag(1, "wrongflag", difficulty=5)

        assert result is False

    def test_submit_flag_without_difficulty(self, mock_htb_client):
        """Test submitting flag without difficulty rating."""
        mock_htb_client.post.return_value = {"success": True}

        api = MachineAPI(mock_htb_client)
        result = api.submit_flag(1, "abc123def456")

        assert result is True
        # Verify difficulty was not included in payload
        call_args = mock_htb_client.post.call_args
        payload = call_args[1]["json"]
        assert "difficulty" not in payload or payload.get("difficulty") is None

    def test_get_machine_detailed(self, mock_htb_client):
        """Test getting detailed machine information."""
        mock_htb_client.get.return_value = {
            "info": {
                "id": 1,
                "name": "TestBox",
                "os": "Linux",
                "difficulty": "Medium",
                "points": 30,
                "userBlood": {"username": "hacker1"},
                "rootBlood": {"username": "hacker2"},
            }
        }

        api = MachineAPI(mock_htb_client)
        result = api.get_machine_detailed(1)

        assert result.name == "TestBox"
        # Blood info should be present
        assert result.user_blood is not None or result.userBlood is not None

    def test_get_machine_activity(self, mock_htb_client):
        """Test getting machine activity."""
        mock_htb_client.get.return_value = {
            "info": {
                "activity": [
                    {"user": "user1", "type": "user"},
                    {"user": "user2", "type": "root"},
                ]
            }
        }

        api = MachineAPI(mock_htb_client)
        result = api.get_machine_activity(1)

        assert len(result) == 2
        assert result[0]["user"] == "user1"

    def test_search_machine_with_none_name_in_results(self, mock_htb_client):
        """Test search when API returns machines with None names (regression test)."""
        # This was the original bug - API returned search results with None names
        # The search tries multiple direct endpoints first, then search endpoints
        mock_htb_client.get.side_effect = [
            Exception("Direct lookup failed"),  # /machine/profile/TestBox
            Exception("Direct lookup failed"),  # /machine/profile/testbox
            Exception("Direct lookup failed"),  # /machine/profile/Testbox
            # Now it tries search endpoints - this one returns results with None name
            {
                "machines": [
                    {"id": 1, "name": None, "os": "Linux", "points": 20},  # None name
                    {
                        "id": 2,
                        "name": "TestBox",
                        "os": "Linux",
                        "difficulty": "Medium",
                        "points": 30,
                    },
                ]
            },
        ]

        api = MachineAPI(mock_htb_client)
        # Should not raise AttributeError on None.lower()
        result = api.search_machine("TestBox")

        assert result is not None
        assert result.name == "TestBox"
        assert result.id == 2

    def test_search_machine_all_none_names(self, mock_htb_client):
        """Test search when all results have None names."""
        # Mock all the attempts - when none match, it should return None
        mock_htb_client.get.side_effect = [
            Exception("Direct lookup failed"),  # /machine/profile/TestBox
            Exception("Direct lookup failed"),  # /machine/profile/testbox
            Exception("Direct lookup failed"),  # /machine/profile/Testbox
            {
                "machines": [
                    {"id": 1, "name": None, "os": "Linux", "points": 20},
                    {"id": 2, "name": None, "os": "Windows", "points": 30},
                ]
            },
            Exception("Next search endpoint failed"),
            Exception("Next search endpoint failed"),
            Exception("List machines failed"),  # Fallback also fails
        ]

        api = MachineAPI(mock_htb_client)
        # Should not crash even if all names are None
        result = api.search_machine("TestBox")

        assert result is None
