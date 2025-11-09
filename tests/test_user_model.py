"""Tests for User model."""


from htb_admin.models.user import User


class TestUser:
    """Tests for User model."""

    def test_user_creation(self):
        """Test creating a basic user."""
        user = User(
            id=12345,
            name="testuser",
        )

        assert user.id == 12345
        assert user.name == "testuser"
        assert user.points == 0  # Default value

    def test_user_with_optional_fields(self):
        """Test user with all optional fields."""
        user = User(
            id=12345,
            name="testuser",
            points=500,
            user_owns=10,
            system_owns=8,
            avatar="/storage/avatars/test.png",
            country_name="United States",
            country_code="US",
        )

        assert user.points == 500
        assert user.user_owns == 10
        assert user.system_owns == 8
        assert user.avatar == "/storage/avatars/test.png"
        assert user.country_name == "United States"
        assert user.country_code == "US"

    def test_user_with_extra_fields(self):
        """Test that user ignores extra fields from API."""
        user = User(
            id=12345,
            name="testuser",
            ranking=100,
            extra_field="should be ignored",
            another_field=123,
        )

        assert user.id == 12345
        # Extra fields should be ignored, not raise errors

    def test_user_minimal_required_fields(self):
        """Test user with only required fields."""
        user = User(
            id=1,
            name="user",
        )

        assert user.id == 1
        assert user.name == "user"
        # Optional fields have defaults
        assert user.points == 0
        assert user.user_owns == 0

    def test_user_with_team(self):
        """Test user with team information."""
        user = User(
            id=12345,
            name="testuser",
            team={"id": 1, "name": "TestTeam"},
        )

        assert user.team is not None
        assert user.team["name"] == "TestTeam"

    def test_user_with_bloods(self):
        """Test user with blood achievements."""
        user = User(
            id=12345,
            name="testuser",
            user_bloods=5,
            system_bloods=3,
            challenge_bloods=2,
        )

        assert user.user_bloods == 5
        assert user.system_bloods == 3
        assert user.challenge_bloods == 2
