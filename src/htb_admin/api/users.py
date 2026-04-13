"""User API endpoints."""

from typing import Any

from htb_admin.api.client import HTBClient
from htb_admin.models.user import User, UserContent
from htb_admin.utils.formatters import print_debug


class UserAPI:
    """User API operations."""

    def __init__(self, client: HTBClient):
        """Initialize user API."""
        self.client = client

    def get_current_user(self) -> User:
        """
        Get current authenticated user info.

        Returns:
            Current user with full profile data
        """
        # First get user ID from /user/info
        data = self.client.get("/user/info")
        user_id = None

        if "info" in data:
            user_id = data["info"].get("id")
        elif "id" in data:
            user_id = data.get("id")

        # If we have user ID, get full profile with owns/points data
        if user_id:
            return self.get_user_by_id(user_id)

        # Fallback to basic info (won't have owns/points)
        if "info" in data:
            return User(**data["info"])
        return User(**data)

    def get_user_by_id(self, user_id: int) -> User:
        """
        Get user by ID.

        Args:
            user_id: User ID

        Returns:
            User details
        """
        data = self.client.get(f"/user/profile/basic/{user_id}")
        if "profile" in data:
            return User(**data["profile"])
        return User(**data)

    def search_user(self, username: str) -> User | None:
        """
        Search for a user by username or ID.

        Args:
            username: Username or user ID to search

        Returns:
            User if found, None otherwise
        """
        try:
            # Method 1: If it's a numeric ID, try direct lookup first
            if username.isdigit():
                try:
                    return self.get_user_by_id(int(username))
                except Exception as e:
                    print_debug(f"search_user: ID lookup failed for {username!r}: {e}")

            # Method 2: Try the search/fetch endpoint (for username search)
            try:
                data = self.client.get("/search/fetch", params={"query": username})

                if "users" in data and len(data["users"]) > 0:
                    # Find exact match first
                    for user_data in data["users"]:
                        user_value = user_data.get("value", "")
                        if user_value.lower() == username.lower():
                            # Found exact match, get user ID and fetch full profile
                            user_id = user_data.get("id")
                            if user_id:
                                return self.get_user_by_id(user_id)

                    # No exact match, return first result
                    user_id = data["users"][0].get("id")
                    if user_id:
                        return self.get_user_by_id(user_id)
            except Exception as e:
                print_debug(f"search_user: /search/fetch failed for {username!r}: {e}")

            # Method 3: Try direct profile lookup by username
            try:
                data = self.client.get(f"/user/profile/basic/{username}")
                if "profile" in data:
                    return User(**data["profile"])
                return User(**data)
            except Exception as e:
                print_debug(f"search_user: /user/profile/basic/ failed for {username!r}: {e}")

            return None

        except Exception as e:
            print_debug(f"search_user: outer failure for {username!r}: {e}")
            return None

    def get_user_content(self, user_id: int) -> UserContent | None:
        """
        Get content created by a user (machines, challenges, etc).

        Args:
            user_id: User ID

        Returns:
            UserContent with created machines, challenges, sherlocks, and writeups
        """
        try:
            data = self.client.get(f"/user/profile/content/{user_id}")
            if "profile" in data and "content" in data["profile"]:
                return UserContent(**data["profile"]["content"])
            return None
        except Exception as e:
            print_debug(f"get_user_content failed for user {user_id}: {e}")
            return None
