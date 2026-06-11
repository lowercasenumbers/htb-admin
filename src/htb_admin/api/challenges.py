"""Challenge API endpoints."""

from datetime import datetime
from pathlib import Path

from htb_admin.api.client import HTBClient
from htb_admin.models.challenge import Challenge, ChallengeCategory, ChallengeInstance
from htb_admin.utils.formatters import print_debug


class ChallengeAPI:
    """Challenge API operations."""

    def __init__(self, client: HTBClient):
        """Initialize challenge API."""
        self.client = client

    def list_challenges(
        self,
        retired: bool = False,
        category: str | None = None,
        limit: int | None = None,
    ) -> list[Challenge]:
        """
        List challenges.

        Args:
            retired: Include retired challenges
            category: Filter by category name
            limit: Maximum number of challenges to return

        Returns:
            List of challenges
        """
        challenges = []
        last_error = None

        # Try different endpoints
        endpoints_to_try = [
            "/challenge/list",
            "/challenges/list",
            "/challenge/paginated",
            "/challenges",
        ]

        for endpoint in endpoints_to_try:
            try:
                params = {}
                if retired:
                    params["retired"] = "true"

                data = self.client.get(endpoint, params=params if params else None)
                challenges = self._parse_challenge_response(data)

                if challenges:
                    break
            except Exception as e:
                last_error = e
                continue

        if not challenges and last_error:
            raise last_error

        # Filter by category if specified
        if category:
            category_lower = category.lower()
            challenges = [
                c for c in challenges if c.category and c.category.lower() == category_lower
            ]

        # Apply limit
        if limit and len(challenges) > limit:
            challenges = challenges[:limit]

        return challenges

    def _parse_challenge_response(self, data: dict | list) -> list[Challenge]:
        """Parse challenge data from API response."""
        challenges = []

        if isinstance(data, list):
            for item in data:
                try:
                    challenges.append(Challenge(**item))
                except Exception as e:
                    print_debug(f"Skipping challenge record: {e}")
                    continue
        elif isinstance(data, dict):
            # Check for nested data structures
            items = None
            if "challenges" in data:
                items = data["challenges"]
            elif "data" in data:
                items = data["data"]
            elif "info" in data:
                items = data["info"]

            if items and isinstance(items, list):
                for item in items:
                    try:
                        challenges.append(Challenge(**item))
                    except Exception as e:
                        print_debug(f"Skipping challenge record: {e}")
                        continue

        return challenges

    def search_challenge(self, name: str) -> Challenge | None:
        """
        Search for a challenge by name.

        Args:
            name: Challenge name (case-insensitive)

        Returns:
            Challenge if found, None otherwise
        """
        # Method 1: Try direct info lookup
        try:
            # Try by name
            data = self.client.get(f"/challenge/info/{name}")
            if "challenge" in data:
                return Challenge(**data["challenge"])
            elif "info" in data:
                return Challenge(**data["info"])
            elif "id" in data and "name" in data:
                return Challenge(**data)
        except Exception as e:
            print_debug(f"search_challenge: direct lookup failed for {name!r}: {e}")

        # Method 2: Try search endpoint
        try:
            data = self.client.get("/search/fetch", params={"query": name})
            if "challenges" in data:
                for item in data["challenges"]:
                    item_name = item.get("name", item.get("value", ""))
                    if item_name.lower() == name.lower():
                        # Get full challenge info
                        challenge_id = item.get("id")
                        if challenge_id:
                            return self.get_challenge(challenge_id)
        except Exception as e:
            print_debug(f"search_challenge: /search/fetch failed for {name!r}: {e}")

        # Method 3: Search through list
        try:
            challenges = self.list_challenges(retired=False)
            for challenge in challenges:
                if challenge.name.lower() == name.lower():
                    return challenge

            # Also try retired
            challenges = self.list_challenges(retired=True)
            for challenge in challenges:
                if challenge.name.lower() == name.lower():
                    return challenge
        except Exception as e:
            print_debug(f"search_challenge: list search failed for {name!r}: {e}")

        return None

    def get_challenge(self, challenge_id: int) -> Challenge:
        """
        Get challenge details by ID.

        Args:
            challenge_id: Challenge ID

        Returns:
            Challenge details
        """
        data = self.client.get(f"/challenge/info/{challenge_id}")

        if "challenge" in data:
            return Challenge(**data["challenge"])
        elif "info" in data:
            return Challenge(**data["info"])
        return Challenge(**data)

    def download_challenge(self, challenge_id: int, output_dir: Path | None = None) -> Path:
        """
        Download challenge files.

        Args:
            challenge_id: Challenge ID
            output_dir: Directory to save files (default: current directory)

        Returns:
            Path to downloaded file
        """
        if output_dir is None:
            output_dir = Path.cwd()

        # Get challenge info for filename
        challenge = self.get_challenge(challenge_id)

        # Download the file via the shared client (auth, base_url, debug logging)
        with self.client.stream(
            "GET",
            f"/challenge/download/{challenge_id}",
            timeout=60.0,
        ) as response:
            # Determine filename from headers or use challenge name
            content_disposition = response.headers.get("content-disposition", "")
            if "filename=" in content_disposition:
                filename = content_disposition.split("filename=")[1].strip("\"'")
            else:
                filename = f"{challenge.name}.zip"

            # Sanitize filename
            filename = "".join(c for c in filename if c.isalnum() or c in ".-_")

            output_path = output_dir / filename

            with open(output_path, "wb") as f:
                for chunk in response.iter_bytes(chunk_size=8192):
                    f.write(chunk)

        return output_path

    def start_instance(self, challenge_id: int) -> ChallengeInstance:
        """
        Start a challenge Docker instance.

        Args:
            challenge_id: Challenge ID

        Returns:
            Challenge instance details
        """
        import time

        # Start the instance — endpoint discovered from HTB frontend JS:
        # POST /challenge/start/vm/{id} with no body, ID in the URL path
        data = self.client.post(f"/challenge/start/vm/{challenge_id}")
        instance_id = data.get("id", 0)

        # Poll for the instance to be ready with IP/port
        max_retries = 10
        for _ in range(max_retries):
            try:
                challenge = self.get_challenge(challenge_id)

                if challenge.docker_ip:
                    # Format port - can be list, int, or string
                    port = challenge.docker_ports
                    if isinstance(port, list) and port:
                        port = port[0]

                    return ChallengeInstance(
                        id=instance_id,
                        challenge_id=challenge_id,
                        challenge_name=challenge.name,
                        ip=challenge.docker_ip,
                        port=port,
                    )
            except Exception:
                pass

            time.sleep(1)

        # Return what we have even if no IP yet
        try:
            challenge = self.get_challenge(challenge_id)
            return ChallengeInstance(
                id=instance_id,
                challenge_id=challenge_id,
                challenge_name=challenge.name,
                ip=challenge.docker_ip,
                port=(
                    challenge.docker_ports[0]
                    if isinstance(challenge.docker_ports, list) and challenge.docker_ports
                    else challenge.docker_ports
                ),
            )
        except Exception:
            return ChallengeInstance(
                id=instance_id,
                challenge_id=challenge_id,
                challenge_name="",
                ip=None,
                port=None,
            )

    def stop_instance(self, challenge_id: int) -> bool:
        """
        Stop a challenge Docker instance.

        Args:
            challenge_id: Challenge ID

        Returns:
            True if successful
        """
        self.client.post(f"/challenge/stop/vm/{challenge_id}")
        return True

    def submit_flag(
        self,
        challenge_id: int,
        flag: str,
        difficulty: int | None = None,
    ) -> tuple[bool, str]:
        """
        Submit a flag for a challenge.

        Args:
            challenge_id: Challenge ID
            flag: Flag value
            difficulty: Optional difficulty rating (10-100, multiples of 10)

        Returns:
            Tuple of (success, message)
        """
        payload: dict = {"challenge_id": challenge_id, "flag": flag}
        if difficulty is not None:
            payload["difficulty"] = difficulty

        data = self.client.post("/challenge/own", json=payload)

        success = (
            data.get("success", False)
            or data.get("correct", False)
            or data.get("isCorrect", False)
            or data.get("status") in ("success", "correct")
        )
        message = data.get("message", "Flag submitted")

        # Fallback: treat "congratulations" in the message as a success indicator
        # when all structured fields fail (e.g. API returns success=0 on first solve).
        if not success and "congratulations" in message.lower():
            success = True

        return success, message

    def get_categories(self) -> list[ChallengeCategory]:
        """
        Get available challenge categories.

        Returns:
            List of categories
        """
        categories = []

        try:
            data = self.client.get("/challenge/categories/list")

            items = data.get("info", data.get("data", data.get("categories", [])))
            if isinstance(items, list):
                for item in items:
                    try:
                        categories.append(ChallengeCategory(**item))
                    except Exception:
                        continue
        except Exception:
            pass

        return categories

    def get_unreleased_challenge(self) -> Challenge | None:
        """
        Get the upcoming unreleased challenge.

        Returns:
            Unreleased challenge if found, None otherwise
        """
        # Try unreleased endpoint
        unreleased_endpoints = [
            "/challenge/unreleased",
            "/challenge/upcoming",
            "/challenges/unreleased",
        ]

        for endpoint in unreleased_endpoints:
            try:
                data = self.client.get(endpoint)

                if isinstance(data, dict):
                    if "challenge" in data:
                        return Challenge(**data["challenge"])
                    elif "info" in data and isinstance(data["info"], dict):
                        return Challenge(**data["info"])
                    elif "data" in data and isinstance(data["data"], dict):
                        return Challenge(**data["data"])
            except Exception:
                continue

        # Fallback: search through all challenges for unreleased ones
        try:
            challenges = self.list_challenges(retired=False)
            now = datetime.now()
            for challenge in challenges:
                if challenge.release_date and challenge.release_date > now:
                    return challenge
        except Exception:
            pass

        return None

    def get_active_instance(self, challenge_id: int) -> ChallengeInstance | None:
        """
        Get the active instance for a challenge if one exists.

        Args:
            challenge_id: Challenge ID

        Returns:
            Active instance or None
        """
        try:
            challenge = self.get_challenge(challenge_id)
            if challenge.docker_ip:
                return ChallengeInstance(
                    challenge_id=challenge_id,
                    challenge_name=challenge.name,
                    ip=challenge.docker_ip,
                    port=challenge.docker_ports,
                )
        except Exception as e:
            print_debug(f"get_active_instance: failed for challenge {challenge_id}: {e}")

        return None
