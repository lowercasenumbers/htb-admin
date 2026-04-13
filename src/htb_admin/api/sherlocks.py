"""Sherlock API endpoints."""

from pathlib import Path
from urllib.parse import urlparse

import httpx

from htb_admin.api.client import HTBClient
from htb_admin.models.sherlock import Sherlock, SherlockTask
from htb_admin.utils.formatters import print_debug


class SherlockAPI:
    """Sherlock API operations."""

    def __init__(self, client: HTBClient):
        """Initialize sherlock API."""
        self.client = client

    def list_sherlocks(
        self,
        retired: bool = False,
        category: str | None = None,
        limit: int | None = None,
    ) -> list[Sherlock]:
        """
        List sherlocks.

        Args:
            retired: If True, show retired sherlocks; otherwise active
            category: Filter by category name
            limit: Maximum number to return

        Returns:
            List of sherlocks
        """
        sherlocks = []
        page = 1
        state = "retired" if retired else "active"

        while True:
            params: dict = {"page": page, "state": state}

            print_debug(f"Fetching sherlocks page {page} (state={state})")
            data = self.client.get("/sherlocks", params=params)

            # Parse sherlocks from response
            page_sherlocks = self._parse_sherlock_response(data)
            sherlocks.extend(page_sherlocks)

            # Check limit
            if limit is not None and len(sherlocks) >= limit:
                sherlocks = sherlocks[:limit]
                break

            # Check pagination
            if isinstance(data, dict) and "meta" in data:
                meta = data["meta"]
                if page >= meta.get("last_page", 1):
                    break
                page += 1
            else:
                break

        # Filter by category if specified
        if category:
            category_lower = category.lower()
            sherlocks = [
                s
                for s in sherlocks
                if s.category_name and s.category_name.lower() == category_lower
            ]

        # Apply limit after category filter
        if limit and len(sherlocks) > limit:
            sherlocks = sherlocks[:limit]

        return sherlocks

    def _parse_sherlock_response(self, data: dict | list) -> list[Sherlock]:
        """Parse sherlock data from API response."""
        sherlocks = []

        if isinstance(data, list):
            for item in data:
                try:
                    sherlocks.append(Sherlock(**item))
                except Exception:
                    continue
        elif isinstance(data, dict):
            items = None
            if "data" in data:
                items = data["data"]
            elif "sherlocks" in data:
                items = data["sherlocks"]
            elif "info" in data:
                items = data["info"]

            if items and isinstance(items, list):
                for item in items:
                    try:
                        sherlocks.append(Sherlock(**item))
                    except Exception:
                        continue

        return sherlocks

    def search_sherlock(self, name: str) -> Sherlock | None:
        """
        Search for a sherlock by name.

        Args:
            name: Sherlock name (case-insensitive)

        Returns:
            Sherlock if found, None otherwise
        """
        # Method 1: Try direct name lookup (works for unreleased sherlocks too)
        try:
            print_debug(f"Trying direct name lookup: /sherlocks/{name}")
            data = self.client.get(f"/sherlocks/{name}")
            if isinstance(data, dict):
                sherlock_data = data.get("data", data.get("info", data))
                if isinstance(sherlock_data, dict) and "id" in sherlock_data:
                    return Sherlock(**sherlock_data)
        except Exception:
            pass

        # Method 2: Try search endpoint
        try:
            data = self.client.get("/search/fetch", params={"query": name})
            if "sherlocks" in data:
                for item in data["sherlocks"]:
                    item_name = item.get("name", item.get("value", ""))
                    if item_name.lower() == name.lower():
                        sherlock_id = item.get("id")
                        if sherlock_id:
                            return self.get_sherlock(sherlock_id)
        except Exception:
            pass

        # Method 3: Search through active list
        try:
            sherlocks = self.list_sherlocks(retired=False)
            for sherlock in sherlocks:
                if sherlock.name.lower() == name.lower():
                    return sherlock
        except Exception:
            pass

        # Method 4: Search through retired list
        try:
            sherlocks = self.list_sherlocks(retired=True)
            for sherlock in sherlocks:
                if sherlock.name.lower() == name.lower():
                    return sherlock
        except Exception:
            pass

        return None

    def get_unreleased_sherlock(self) -> Sherlock | None:
        """
        Get the upcoming unreleased sherlock.

        Tries dedicated API endpoints first, then falls back to
        filtering active sherlocks by release_date.

        Returns:
            Sherlock if found, None otherwise
        """
        # Try dedicated unreleased endpoints (like machines/challenges have)
        unreleased_endpoints = [
            "/sherlock/unreleased",
            "/sherlock/upcoming",
            "/sherlocks/unreleased",
            "/sherlocks/upcoming",
        ]

        for endpoint in unreleased_endpoints:
            try:
                print_debug(f"Trying unreleased endpoint: {endpoint}")
                data = self.client.get(endpoint)
                if isinstance(data, dict):
                    sherlock_data = data.get("data", data.get("info", data))
                    if isinstance(sherlock_data, dict) and "id" in sherlock_data:
                        sherlock = Sherlock(**sherlock_data)
                        if not sherlock.is_released:
                            return sherlock
                    elif isinstance(sherlock_data, list):
                        for item in sherlock_data:
                            try:
                                sherlock = Sherlock(**item)
                                if not sherlock.is_released:
                                    return sherlock
                            except Exception:
                                continue
            except Exception:
                continue

        # Fallback: search through active sherlocks by release_date
        try:
            print_debug("Falling back to active list scan for unreleased sherlock")
            sherlocks = self.list_sherlocks(retired=False)
            for sherlock in sherlocks:
                if not sherlock.is_released:
                    return sherlock
        except Exception:
            pass

        return None

    def get_sherlock(self, sherlock_id: int) -> Sherlock:
        """
        Get sherlock details by ID.

        Args:
            sherlock_id: Sherlock ID

        Returns:
            Sherlock details
        """
        data = self.client.get(f"/sherlocks/{sherlock_id}")

        if isinstance(data, dict):
            if "data" in data:
                return Sherlock(**data["data"])
            elif "info" in data:
                return Sherlock(**data["info"])
        return Sherlock(**data)

    def get_tasks(self, sherlock_id: int) -> list[SherlockTask]:
        """
        Get tasks/questions for a sherlock.

        Args:
            sherlock_id: Sherlock ID

        Returns:
            List of SherlockTask objects
        """
        data = self.client.get(f"/sherlocks/{sherlock_id}/tasks")
        tasks = []

        if isinstance(data, list):
            for item in data:
                try:
                    tasks.append(SherlockTask(**item))
                except Exception:
                    continue
        elif isinstance(data, dict):
            items = data.get("data", data.get("tasks", data.get("info", [])))
            if isinstance(items, list):
                for item in items:
                    try:
                        tasks.append(SherlockTask(**item))
                    except Exception:
                        continue

        return tasks

    def download_sherlock(self, sherlock_id: int, output_dir: Path | None = None) -> Path:
        """
        Download sherlock evidence files.

        Args:
            sherlock_id: Sherlock ID
            output_dir: Directory to save files (default: current directory)

        Returns:
            Path to downloaded file
        """
        if output_dir is None:
            output_dir = Path.cwd()

        # Get sherlock info for filename
        sherlock = self.get_sherlock(sherlock_id)

        # Ask the API for a download link. The API may return either an HTB-relative
        # path or a fully-qualified pre-signed URL (e.g. S3). For HTB endpoints we
        # route through the shared client so auth/debug logging are consistent; for
        # external pre-signed URLs we use a bare httpx stream (and DON'T leak the
        # bearer token to a third party).
        data = self.client.get(f"/sherlocks/{sherlock_id}/download_link")
        download_url = None

        if isinstance(data, dict):
            download_url = data.get("url", data.get("link", data.get("data")))
            if isinstance(download_url, dict):
                download_url = download_url.get("url", download_url.get("link"))

        # Decide the path we will actually fetch from.
        external_url: str | None = None
        if download_url:
            if download_url.startswith("http://") or download_url.startswith("https://"):
                # Pre-signed/external — use bare client, no auth header.
                base_url = str(self.client.base_url).rstrip("/")
                if urlparse(download_url).netloc == urlparse(base_url).netloc:
                    relative_endpoint = download_url[len(base_url) :]
                else:
                    external_url = download_url
                    relative_endpoint = None
            else:
                # API returned a relative path — use shared client.
                relative_endpoint = (
                    download_url if download_url.startswith("/") else f"/{download_url}"
                )
        else:
            # Fallback: try the direct download endpoint
            relative_endpoint = f"/sherlocks/{sherlock_id}/download"

        print_debug(f"Download URL: {external_url or relative_endpoint}")

        # Open the stream, either via the shared client or as an external fetch.
        if external_url:
            stream_ctx = httpx.stream(
                "GET",
                external_url,
                timeout=120.0,
                follow_redirects=True,
            )
        else:
            stream_ctx = self.client.stream(
                "GET",
                relative_endpoint,
                timeout=120.0,
            )

        with stream_ctx as response:
            if external_url:
                response.raise_for_status()

            # Determine filename from headers or use sherlock name
            content_disposition = response.headers.get("content-disposition", "")
            if "filename=" in content_disposition:
                filename = content_disposition.split("filename=")[1].strip("\"'")
            else:
                filename = f"{sherlock.name}.zip"

            # Sanitize filename
            filename = "".join(c for c in filename if c.isalnum() or c in ".-_")

            output_path = output_dir / filename

            with open(output_path, "wb") as f:
                for chunk in response.iter_bytes(chunk_size=8192):
                    f.write(chunk)

        return output_path

    def submit_task(
        self,
        sherlock_id: int,
        task_id: int,
        flag: str,
    ) -> tuple[bool, str]:
        """
        Submit an answer for a sherlock task.

        Args:
            sherlock_id: Sherlock ID
            task_id: Task ID
            flag: Answer to submit

        Returns:
            Tuple of (success, message)
        """
        data = self.client.post(
            f"/sherlocks/{sherlock_id}/tasks/{task_id}/flag",
            json={"flag": flag},
        )

        # Don't sniff message text — see comment in challenges.submit_flag.
        success = (
            data.get("success", False)
            or data.get("correct", False)
            or data.get("isCorrect", False)
            or data.get("status") in ("success", "correct")
        )
        message = data.get("message", "Answer submitted")

        return success, message
