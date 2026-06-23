"""Machine API endpoints."""

from datetime import datetime

from htb_admin.api.client import HTBAPIError, HTBClient
from htb_admin.models.machine import Machine, MachineInstance
from htb_admin.utils.formatters import print_debug
from htb_admin.utils.vpn_detector import detect_vpn_connection


class MachineAPI:
    """Machine API operations."""

    def __init__(self, client: HTBClient):
        """Initialize machine API."""
        self.client = client

    def list_machines(
        self,
        active: bool = True,
        retired: bool = False,
        limit: int | None = None,
    ) -> list[Machine]:
        """
        List machines.

        Args:
            active: Include active machines
            retired: Include retired machines
            limit: Maximum number of machines to return (None = all)

        Returns:
            List of machines
        """
        machines = []
        last_error = None

        # Try different endpoints
        endpoints_to_try = []

        if active:
            endpoints_to_try.extend(
                [
                    "/machine/paginated",
                    "/machines/paginated",
                    "/machine/list/paginated",
                    "/search/fetch",  # Try search with empty query
                    "/machine/list",
                    "/machines/list",
                ]
            )

        if retired:
            endpoints_to_try.extend(
                [
                    "/machine/paginated/retired",
                    "/machines/paginated/retired",
                    "/machine/list/retired/paginated",
                    "/machine/list/retired",
                    "/machines/list/retired",
                ]
            )

        for endpoint in endpoints_to_try:
            try:
                # Try with pagination parameters if it's a paginated endpoint
                if "paginated" in endpoint:
                    # Fetch machines with pagination
                    machines = self._fetch_paginated(endpoint, limit)
                elif endpoint == "/search/fetch":
                    # Search endpoint might need a query parameter
                    data = self.client.get(endpoint, params={"query": ""})
                    machines = self._parse_machine_response(data)
                else:
                    data = self.client.get(endpoint)
                    machines = self._parse_machine_response(data)

                # If we got machines, return them
                if machines:
                    break
            except Exception as e:
                # Save error and try next endpoint
                last_error = e
                continue

        # If no machines found and we have an error, raise it
        if not machines and last_error:
            raise last_error

        # Mark machines as retired if we fetched from retired endpoints
        # (HTB API doesn't always set the retired field correctly)
        if retired and not active:
            for machine in machines:
                machine.retired = True

        return machines

    def _parse_machine_response(self, data: dict | list) -> list[Machine]:  # type: ignore
        """
        Parse machine data from API response.

        Args:
            data: API response data

        Returns:
            List of Machine objects
        """
        machines = []

        # Handle different response formats
        if isinstance(data, list):
            for item in data:
                machines.append(Machine(**item))
        elif isinstance(data, dict):
            if "data" in data:
                items = data["data"]
                if isinstance(items, list):
                    for item in items:
                        machines.append(Machine(**item))
                elif isinstance(items, dict):
                    # Might be paginated response with data as object
                    if "data" in items and isinstance(items["data"], list):
                        for item in items["data"]:
                            machines.append(Machine(**item))
            elif "machines" in data:
                items = data["machines"]
                if isinstance(items, list):
                    for item in items:
                        machines.append(Machine(**item))
            elif "info" in data:
                # Some endpoints return info key
                items = data["info"]
                if isinstance(items, list):
                    for item in items:
                        machines.append(Machine(**item))

        return machines

    def _fetch_paginated(self, endpoint: str, limit: int | None = None) -> list[Machine]:
        """
        Fetch machines from a paginated endpoint.

        Args:
            endpoint: API endpoint to fetch from
            limit: Maximum number of machines to return (None = all)

        Returns:
            List of Machine objects
        """
        machines = []
        page = 1
        per_page = 100  # API max per page

        while True:
            # Fetch current page
            data = self.client.get(endpoint, params={"per_page": per_page, "page": page})

            # Parse machines from this page
            page_machines = self._parse_machine_response(data)
            machines.extend(page_machines)

            # Check if we have enough machines
            if limit is not None and len(machines) >= limit:
                # Trim to exact limit
                machines = machines[:limit]
                break

            # Check if there are more pages
            if isinstance(data, dict) and "meta" in data:
                meta = data["meta"]
                if page >= meta.get("last_page", 1):
                    # No more pages
                    break
                page += 1
            else:
                # No pagination metadata, assume single page
                break

        return machines

    def search_machine(self, name: str) -> Machine | None:
        """
        Search for a machine by name.

        Args:
            name: Machine name (case-insensitive)

        Returns:
            Machine if found, None otherwise
        """
        # Method 1: Try direct profile lookup by name (most reliable)
        direct_endpoints = [
            f"/machine/profile/{name}",
            f"/machine/profile/{name.lower()}",
            f"/machine/profile/{name.capitalize()}",
        ]

        for endpoint in direct_endpoints:
            try:
                data = self.client.get(endpoint)
                if "info" in data:
                    # Successfully got machine info
                    machine_data = data["info"]
                    return Machine(**machine_data)
                elif isinstance(data, dict) and "id" in data and "name" in data:
                    return Machine(**data)
            except Exception:
                # Log error but continue trying
                continue

        # Method 2: Try search endpoint
        search_endpoints = [
            "/search/fetch",
            "/search",
            "/machines/search",
        ]

        for endpoint in search_endpoints:
            try:
                data = self.client.get(endpoint, params={"query": name})

                # Look for machines in response
                machines_data = None
                if isinstance(data, list):
                    machines_data = data
                elif "machines" in data:
                    machines_data = data["machines"]
                elif "data" in data:
                    machines_data = data["data"]

                if machines_data:
                    for item in machines_data:
                        item_name = item.get("name") if isinstance(item, dict) else None
                        if item_name and item_name.lower() == name.lower():
                            return Machine(**item)
            except Exception:
                continue

        # Method 3: Fallback to listing (slower)
        try:
            # Try active machines first
            machines = self.list_machines(active=True, retired=False)
            for machine in machines:
                if machine.name and machine.name.lower() == name.lower():
                    return machine

            # Try retired machines
            machines = self.list_machines(active=False, retired=True)
            for machine in machines:
                if machine.name and machine.name.lower() == name.lower():
                    return machine
        except Exception:
            pass

        return None

    def get_machine(self, machine_id: int) -> Machine:
        """
        Get machine details by ID.

        Args:
            machine_id: Machine ID

        Returns:
            Machine details
        """
        data = self.client.get(f"/machine/profile/{machine_id}")
        if "info" in data:
            return Machine(**data["info"])
        return Machine(**data)

    def get_machine_detailed(self, machine_id: int) -> Machine:
        """
        Get detailed machine information including bloods.

        Args:
            machine_id: Machine ID

        Returns:
            Detailed machine information
        """
        data = self.client.get(f"/machine/profile/{machine_id}")

        # The "info" section contains all machine data including bloods
        if "info" in data:
            machine_data = data["info"]
        else:
            machine_data = data

        # Blood information should already be in the machine_data from "info"
        # But check if it's at the root level too
        if "userBlood" in data and "userBlood" not in machine_data:
            machine_data["user_blood"] = data["userBlood"]
        if "rootBlood" in data and "rootBlood" not in machine_data:
            machine_data["root_blood"] = data["rootBlood"]

        return Machine(**machine_data)

    def spawn_machine(
        self,
        machine_id: int,
        max_retries: int = 50,
        retry_delay: float = 3.0,
        ensure_vpn_server: bool = True,
    ) -> MachineInstance:
        """
        Spawn a machine instance.

        Args:
            machine_id: Machine ID
            max_retries: Maximum number of retries to fetch IP (default: 50)
            retry_delay: Delay in seconds between retries (default: 10.0)
            ensure_vpn_server: If True, ensures the machine spawns on the
                currently connected VPN server (default: True)

        Returns:
            Machine instance details
        """
        import time

        # Ensure the machine spawns on the correct VPN server
        if ensure_vpn_server:
            print_debug("Checking VPN server before spawn...")
            self._ensure_vpn_server_for_spawn()
        else:
            print_debug("Skipping VPN server check (ensure_vpn_server=False)")

        # Spawn the machine (only returns a message)
        print_debug(f"Sending spawn request for machine_id={machine_id}")
        self.client.post("/vm/spawn", json={"machine_id": machine_id})

        # Poll for the instance details including IP.
        # Use isSpawning as the primary completion signal (same as htb-operator):
        # exit as soon as isSpawning=False, then fall back to the machine profile
        # endpoint if the active-machine response doesn't have an IP yet.
        print_debug(
            f"Polling for spawn completion (max_retries={max_retries}, retry_delay={retry_delay}s)"
        )
        for attempt in range(max_retries):
            active_machines = self.get_active_machines()

            # Find the spawned machine in active instances
            for instance in active_machines:
                if instance.machine_id == machine_id:
                    if instance.ip:
                        # IP is already present — we're done
                        print_debug(
                            f"IP assigned: {instance.ip} (poll attempt {attempt + 1}/{max_retries})"
                        )
                        return instance
                    if not instance.is_spawning:
                        # Spawning finished but IP not yet in active response.
                        # Fall back to machine profile endpoint (mirrors htb-operator behaviour).
                        print_debug(
                            f"isSpawning=False but no IP in active response, checking machine profile (poll attempt {attempt + 1}/{max_retries})"
                        )
                        try:
                            machine = self.get_machine(machine_id)
                            if machine.ip:
                                instance.ip = machine.ip
                                print_debug(f"IP resolved via profile: {instance.ip}")
                                return instance
                        except Exception as e:
                            print_debug(f"Profile lookup failed: {e}")
                        # Profile also had no IP yet — keep polling
                    else:
                        print_debug(
                            f"isSpawning=True, no IP yet (poll attempt {attempt + 1}/{max_retries})"
                        )
                    break

            # Wait before next retry (except on last attempt)
            if attempt < max_retries - 1:
                time.sleep(retry_delay)

        # Exhausted all retries — do one final check before giving up
        total_wait = int(max_retries * retry_delay)
        print_debug(
            f"IP not assigned after {max_retries} attempts ({total_wait}s), doing final check"
        )
        active_machines = self.get_active_machines()
        for instance in active_machines:
            if instance.machine_id == machine_id:
                if instance.ip:
                    print_debug(f"Final check: IP resolved: {instance.ip}")
                    return instance
                print_debug("Final check: machine found but still no IP — timed out")
                raise HTBAPIError(
                    f"Machine spawned but no IP assigned after {total_wait}s. "
                    "HTB may be slow — try 'htb-admin machine list --active' in a moment."
                )

        # Machine not found in active list at all
        print_debug("Final check: machine not in active list — spawn may have failed")
        raise HTBAPIError(
            f"Machine did not appear in active instances after {total_wait}s. "
            "The spawn request may have failed — try again."
        )

    def stop_machine(self, machine_id: int) -> bool:
        """
        Stop a machine instance.

        Args:
            machine_id: Machine ID

        Returns:
            True if successful
        """
        self.client.post("/vm/terminate", json={"machine_id": machine_id})
        return True

    def reset_machine(self, machine_id: int) -> bool:
        """
        Reset a machine instance.

        Args:
            machine_id: Machine ID

        Returns:
            True if successful
        """
        self.client.post("/vm/reset", json={"machine_id": machine_id})
        return True

    def get_active_machines(self) -> list[MachineInstance]:
        """
        Get all active machine instances.

        Returns:
            List of active instances
        """
        print_debug("Fetching active machines...")
        data = self.client.get("/machine/active")
        instances = []

        # Handle different response formats
        if not isinstance(data, dict):
            return instances

        # Check for "info" key
        if "info" in data and data["info"]:
            info = data["info"]

            # Info can be a single object or a list
            if isinstance(info, dict):
                # Single active machine
                items = [info]
            elif isinstance(info, list):
                # Multiple active machines
                items = info
            else:
                return instances
        elif "data" in data:
            items = data["data"] if isinstance(data["data"], list) else [data["data"]]
        elif isinstance(data, list):
            items = data
        else:
            return instances

        # Parse each item
        for item in items:
            if not isinstance(item, dict):
                continue

            # Handle IP being null (when machine is spawning)
            ip = item.get("ip")
            if ip is None:
                ip = ""

            is_spawning = item.get("isSpawning", False)

            instance_data = {
                "id": item.get("id", 0),
                "machine_id": item.get("id", 0),
                "machine_name": item.get("name", ""),
                "ip": ip,
                "is_spawning": is_spawning,
                "vpn_server_id": item.get("vpn_server_id"),
            }

            if "expires_at" in item:
                # Handle datetime parsing
                expires_str = item["expires_at"]
                # The format appears to be "YYYY-MM-DD HH:MM:SS"
                try:
                    instance_data["expires_at"] = datetime.strptime(
                        expires_str, "%Y-%m-%d %H:%M:%S"
                    )
                except (ValueError, TypeError):
                    # Try ISO format as fallback
                    try:
                        instance_data["expires_at"] = datetime.fromisoformat(
                            expires_str.replace("Z", "+00:00")
                        )
                    except (ValueError, TypeError):
                        pass

            instances.append(MachineInstance(**instance_data))

        print_debug(f"Active machines: {len(instances)} instance(s)")
        return instances

    def submit_flag(
        self,
        machine_id: int,
        flag: str,
        difficulty: int | None = None,
    ) -> bool:
        """
        Submit a flag for a machine.

        Args:
            machine_id: Machine ID
            flag: Flag value
            difficulty: Difficulty rating (1-10)

        Returns:
            True if flag is correct
        """
        payload = {
            "flag": flag,
            "id": machine_id,
        }

        if difficulty is not None:
            payload["difficulty"] = difficulty

        data = self.client.post("/machine/own", json=payload, api_version="v5")
        return data.get("success", False) or data.get("status") == "success"

    def get_machine_activity(self, machine_id: int) -> list[dict]:
        """
        Get recent activity for a machine.

        Args:
            machine_id: Machine ID

        Returns:
            List of activity entries (recent flag submissions)
        """
        data = self.client.get(f"/machine/activity/{machine_id}")

        # Handle different response formats
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            # Check for nested structure
            if "info" in data and isinstance(data["info"], dict):
                if "activity" in data["info"]:
                    return data["info"]["activity"]
            elif "activity" in data:
                return data["activity"]
            elif "data" in data:
                return data["data"]

        return []

    def get_unreleased_machine(self) -> Machine | None:
        """
        Get the upcoming unreleased machine.

        Since HTB only has one unreleased machine at a time,
        this returns the single pending release machine.

        Returns:
            Unreleased machine if found, None otherwise
        """
        # Try to get unreleased/upcoming machines
        unreleased_endpoints = [
            "/machine/unreleased",
            "/machine/upcoming",
            "/machines/unreleased",
            "/machines/upcoming",
        ]

        for endpoint in unreleased_endpoints:
            try:
                print_debug(f"Trying endpoint: {endpoint}")
                data = self.client.get(endpoint)

                # Handle different response formats
                machines_data = None
                if isinstance(data, list):
                    machines_data = data
                elif "data" in data:
                    machines_data = (
                        data["data"] if isinstance(data["data"], list) else [data["data"]]
                    )
                elif "machines" in data:
                    machines_data = data["machines"]
                elif "info" in data:
                    # Single machine in info
                    print_debug(f"Endpoint {endpoint} returned machine in 'info' key")
                    return Machine(**data["info"])

                if machines_data:
                    # Return the first unreleased machine
                    for item in machines_data:
                        if isinstance(item, dict):
                            machine = Machine(**item)
                            # Verify it's actually unreleased
                            if not machine.is_released:
                                print_debug(
                                    f"Endpoint {endpoint} returned unreleased machine: id={machine.id}, name={machine.name}"
                                )
                                return machine

            except Exception as e:
                print_debug(f"Endpoint {endpoint} failed: {e}")
                continue

        # Fallback: Search through all machines for unreleased ones
        print_debug("All unreleased endpoints failed, falling back to full machine list scan")
        try:
            all_machines = self.list_machines(active=True, retired=False)
            for machine in all_machines:
                # Check if machine has a future release date
                if machine.release and not machine.is_released:
                    print_debug(
                        f"Found unreleased machine via fallback: id={machine.id}, name={machine.name}"
                    )
                    return machine
        except Exception:
            pass

        return None

    def _ensure_vpn_server_for_spawn(self) -> None:
        """
        Verify VPN connectivity before spawning.

        With dedispawn, machines use dedicated instances so server
        switching is no longer needed. This just verifies the user
        has an active VPN connection.
        """
        try:
            vpn_connection = detect_vpn_connection()

            if not vpn_connection.is_connected:
                import logging

                logging.getLogger(__name__).debug("No VPN connection detected before spawn")

        except Exception:
            pass
