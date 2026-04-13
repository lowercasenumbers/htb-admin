"""Team API endpoints."""

from htb_admin.api.client import HTBClient
from htb_admin.models.team import Team, TeamMember
from htb_admin.utils.formatters import print_debug


class TeamAPI:
    """Team API operations."""

    def __init__(self, client: HTBClient):
        """Initialize team API."""
        self.client = client

    def get_team_by_id(self, team_id: int) -> Team:
        """
        Get team by ID.

        Args:
            team_id: Team ID

        Returns:
            Team details
        """
        # Get basic team info
        data = self.client.get(f"/team/info/{team_id}")
        team_data = data.get("info", data)

        # Get team members separately
        try:
            members_data = self.client.get(f"/team/members/{team_id}")
            members = []
            total_user_owns = 0
            total_system_owns = 0
            total_user_bloods = 0
            total_system_bloods = 0

            for member_data in members_data:
                # Map API fields to TeamMember model
                member_dict = {
                    "id": member_data.get("id"),
                    "name": member_data.get("name"),
                    "avatar": member_data.get("avatar"),
                    "rank": member_data.get("rank_text"),
                    "points": member_data.get("points", 0),
                    "user_owns": member_data.get("user_owns", 0),
                    "system_owns": member_data.get("root_owns", 0),
                    "respects": member_data.get("respects", 0),
                    "user_bloods_count": member_data.get("user_bloods_count", 0),
                    "root_bloods_count": member_data.get("root_bloods_count", 0),
                }
                members.append(TeamMember(**member_dict))

                # Aggregate stats
                total_user_owns += member_data.get("user_owns", 0)
                total_system_owns += member_data.get("root_owns", 0)
                total_user_bloods += member_data.get("user_bloods_count", 0)
                total_system_bloods += member_data.get("root_bloods_count", 0)

            # Extract captain ID from members data or team data
            captain_id = (
                team_data.get("captain", {}).get("id")
                if isinstance(team_data.get("captain"), dict)
                else None
            )

            # Create team object with aggregated data
            team_dict = {**team_data}
            team_dict["members"] = members
            team_dict["member_count"] = len(members)
            team_dict["captain_id"] = captain_id
            team_dict["user_owns"] = total_user_owns
            team_dict["system_owns"] = total_system_owns
            team_dict["user_bloods"] = total_user_bloods
            team_dict["system_bloods"] = total_system_bloods

        except Exception as e:
            # If we can't get members, just return basic team info
            print_debug(f"get_team_by_id: members fetch failed for team {team_id}: {e}")
            team_dict = {**team_data}
            team_dict["members"] = []
            team_dict["member_count"] = 0

        return Team(**team_dict)

    def search_team(self, team_name: str) -> Team | None:
        """
        Search for a team by name or ID.

        Args:
            team_name: Team name or team ID to search

        Returns:
            Team if found, None otherwise
        """
        try:
            # Method 1: If it's a numeric ID, try direct lookup first
            if team_name.isdigit():
                try:
                    return self.get_team_by_id(int(team_name))
                except Exception as e:
                    print_debug(f"search_team: ID lookup failed for {team_name!r}: {e}")

            # Method 2: Try the search/fetch endpoint (for team name search)
            try:
                data = self.client.get("/search/fetch", params={"query": team_name})

                if "teams" in data and len(data["teams"]) > 0:
                    # Find exact match first
                    for team_data in data["teams"]:
                        team_value = team_data.get("value", "")
                        if team_value.lower() == team_name.lower():
                            # Found exact match, get team ID and fetch full profile
                            team_id = team_data.get("id")
                            if team_id:
                                return self.get_team_by_id(team_id)

                    # No exact match, return first result
                    team_id = data["teams"][0].get("id")
                    if team_id:
                        return self.get_team_by_id(team_id)
            except Exception as e:
                print_debug(f"search_team: /search/fetch failed for {team_name!r}: {e}")

            # Method 3: Try direct team info lookup
            try:
                data = self.client.get(f"/team/info/{team_name}")
                if "info" in data:
                    return Team(**data["info"])
                return Team(**data)
            except Exception as e:
                print_debug(f"search_team: /team/info/ failed for {team_name!r}: {e}")

            return None

        except Exception as e:
            print_debug(f"search_team: outer failure for {team_name!r}: {e}")
            return None
