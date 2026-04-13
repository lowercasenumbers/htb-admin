"""ProLab API endpoints."""

from htb_admin.api.client import HTBClient
from htb_admin.models.prolab import (
    ProLab,
    ProLabChangeLog,
    ProLabFlag,
    ProLabMachine,
    ProLabMilestone,
    ProLabProgress,
)
from htb_admin.utils.formatters import print_debug


class ProLabAPI:
    """ProLab API operations."""

    def __init__(self, client: HTBClient):
        """Initialize prolab API."""
        self.client = client

    def list_prolabs(self) -> list[ProLab]:
        """
        List all available prolabs.

        Returns:
            List of ProLab objects
        """
        prolabs = []
        last_error = None

        # Try different endpoints (based on htb-operator, /prolabs is the correct one)
        endpoints_to_try = [
            "/prolabs",
            "/prolab",
            "/prolab/list",
        ]

        for endpoint in endpoints_to_try:
            try:
                data = self.client.get(endpoint)
                prolabs = self._parse_prolab_list(data)

                if prolabs:
                    break
            except Exception as e:
                last_error = e
                continue

        if not prolabs and last_error:
            raise last_error

        return prolabs

    def _parse_prolab_list(self, data: dict | list) -> list[ProLab]:
        """
        Parse prolab list from API response.

        Args:
            data: API response data

        Returns:
            List of ProLab objects
        """
        prolabs = []

        if isinstance(data, list):
            for item in data:
                prolabs.append(ProLab(**item))
        elif isinstance(data, dict):
            # Check for nested data structures
            # HTB API returns: {"status": true, "data": {"count": N, "labs": [...]}}
            if "data" in data:
                inner_data = data["data"]
                if isinstance(inner_data, dict) and "labs" in inner_data:
                    # Standard prolabs response format
                    items = inner_data["labs"]
                    if isinstance(items, list):
                        for item in items:
                            prolabs.append(ProLab(**item))
                elif isinstance(inner_data, list):
                    for item in inner_data:
                        prolabs.append(ProLab(**item))
            elif "labs" in data:
                items = data["labs"]
                if isinstance(items, list):
                    for item in items:
                        prolabs.append(ProLab(**item))
            elif "prolabs" in data:
                items = data["prolabs"]
                if isinstance(items, list):
                    for item in items:
                        prolabs.append(ProLab(**item))
            elif "info" in data:
                items = data["info"]
                if isinstance(items, list):
                    for item in items:
                        prolabs.append(ProLab(**item))

        return prolabs

    def get_prolab(self, prolab_id: int) -> ProLab:
        """
        Get prolab details by ID.

        Args:
            prolab_id: ProLab ID

        Returns:
            ProLab details
        """
        data = self.client.get(f"/prolab/{prolab_id}/info")

        if "data" in data:
            return ProLab(**data["data"])
        elif "info" in data:
            return ProLab(**data["info"])
        return ProLab(**data)

    def search_prolab(self, name: str) -> ProLab | None:
        """
        Search for a prolab by name.

        Args:
            name: ProLab name (case-insensitive)

        Returns:
            ProLab if found, None otherwise
        """
        # Method 1: Try listing all prolabs and searching
        try:
            prolabs = self.list_prolabs()
            for prolab in prolabs:
                if prolab.name.lower() == name.lower():
                    return prolab
                # Also try identifier match
                if prolab.identifier and prolab.identifier.lower() == name.lower():
                    return prolab
        except Exception as e:
            print_debug(f"search_prolab: list_prolabs failed for {name!r}: {e}")

        # Method 2: Try search endpoint
        search_endpoints = [
            "/search/fetch",
            "/search",
        ]

        for endpoint in search_endpoints:
            try:
                data = self.client.get(endpoint, params={"query": name})

                prolabs_data = None
                if "prolabs" in data:
                    prolabs_data = data["prolabs"]
                elif "pro_labs" in data:
                    prolabs_data = data["pro_labs"]

                if prolabs_data:
                    for item in prolabs_data:
                        item_name = item.get("name") if isinstance(item, dict) else None
                        if item_name and item_name.lower() == name.lower():
                            return ProLab(**item)
            except Exception as e:
                print_debug(f"search_prolab: {endpoint} failed for {name!r}: {e}")
                continue

        return None

    def get_prolab_info(self, prolab_id: int) -> ProLab:
        """
        Get detailed prolab information.

        Args:
            prolab_id: ProLab ID

        Returns:
            ProLab with detailed information
        """
        data = self.client.get(f"/prolab/{prolab_id}/info")

        prolab_data = data.get("data", data.get("info", data))
        return ProLab(**prolab_data)

    def get_prolab_flags(self, prolab_id: int) -> list[ProLabFlag]:
        """
        Get flags for a prolab.

        Args:
            prolab_id: ProLab ID

        Returns:
            List of ProLabFlag objects
        """
        data = self.client.get(f"/prolab/{prolab_id}/flags")

        flags = []
        flags_data = data.get("data", data.get("info", data.get("flags", [])))

        if isinstance(flags_data, list):
            for item in flags_data:
                flags.append(ProLabFlag(**item))

        return flags

    def get_prolab_machines(self, prolab_id: int) -> list[ProLabMachine]:
        """
        Get machines for a prolab.

        Args:
            prolab_id: ProLab ID

        Returns:
            List of ProLabMachine objects
        """
        data = self.client.get(f"/prolab/{prolab_id}/machines")

        machines = []
        machines_data = data.get("data", data.get("info", data.get("machines", [])))

        if isinstance(machines_data, list):
            for item in machines_data:
                machines.append(ProLabMachine(**item))

        return machines

    def get_prolab_progress(self, prolab_id: int) -> ProLabProgress:
        """
        Get user progress for a prolab.

        Args:
            prolab_id: ProLab ID

        Returns:
            ProLabProgress object
        """
        data = self.client.get(f"/prolab/{prolab_id}/progress")

        progress_data = data.get("data", data.get("info", data))

        # Parse milestones if present
        milestones = []
        milestones_data = progress_data.get("milestones", [])
        if isinstance(milestones_data, list):
            for item in milestones_data:
                milestones.append(ProLabMilestone(**item))

        return ProLabProgress(
            ownership=progress_data.get("ownership", 0.0),
            ownership_required_for_certification=progress_data.get(
                "ownership_required_for_certification", 100
            ),
            milestones=milestones,
        )

    def get_prolab_changelogs(self, prolab_id: int) -> list[ProLabChangeLog]:
        """
        Get changelogs for a prolab.

        Args:
            prolab_id: ProLab ID

        Returns:
            List of ProLabChangeLog objects
        """
        data = self.client.get(f"/prolab/{prolab_id}/changelogs")

        changelogs = []
        changelogs_data = data.get("data", data.get("info", data.get("changelogs", [])))

        if isinstance(changelogs_data, list):
            for item in changelogs_data:
                changelogs.append(ProLabChangeLog(**item))

        return changelogs

    def submit_flag(self, prolab_id: int, flag: str) -> tuple[bool, str, str | None]:
        """
        Submit a flag for a prolab.

        Args:
            prolab_id: ProLab ID
            flag: Flag string to submit

        Returns:
            Tuple of (success, message, flag_name or None)
        """
        try:
            # Get flags before submission to compare
            flags_before = {f.id: f.owned for f in self.get_prolab_flags(prolab_id)}

            data = self.client.post(f"/prolab/{prolab_id}/flag", json={"flag": flag})

            # Check response for success
            if data.get("status") is True or data.get("success") is True:
                message = data.get("message", "Flag accepted!")

                # Find which flag was just owned by comparing before/after
                flag_name = None
                try:
                    flags_after = self.get_prolab_flags(prolab_id)
                    for f in flags_after:
                        if f.owned and not flags_before.get(f.id, False):
                            flag_name = f.title
                            break
                except Exception:
                    pass

                return (True, message, flag_name)
            else:
                message = data.get("message", "Flag incorrect")
                return (False, message, None)
        except Exception as e:
            return (False, str(e), None)

    def reset_prolab(self, prolab_id: int) -> bool:
        """
        Request a reset for a prolab.

        Args:
            prolab_id: ProLab ID

        Returns:
            True if reset was successful
        """
        # Check reset status first
        data = self.client.get(f"/prolab/{prolab_id}/reset")

        # The reset endpoint might return status info or trigger a reset
        if "status" in data:
            return data.get("status") is True or data.get("status") == "success"

        return True

    def get_prolab_overview(self, prolab_id: int) -> dict:
        """
        Get overview information for a prolab (including social links).

        Args:
            prolab_id: ProLab ID

        Returns:
            Overview data dict
        """
        data = self.client.get(f"/prolab/{prolab_id}/overview")
        return data.get("data", data.get("info", data))

    def get_prolab_detailed(self, prolab_id: int, base_prolab: ProLab | None = None) -> ProLab:
        """
        Get prolab with all detailed information including progress and flags.

        Args:
            prolab_id: ProLab ID
            base_prolab: Optional base ProLab from list (preserves fields not in /info)

        Returns:
            ProLab with all details populated
        """
        # Get base info from /info endpoint
        prolab = self.get_prolab_info(prolab_id)

        # Merge fields from base_prolab that aren't in /info response
        # (skill_level, designated_category, team, level, etc.)
        if base_prolab:
            if not prolab.skill_level and base_prolab.skill_level:
                prolab.skill_level = base_prolab.skill_level
            if not prolab.designated_category and base_prolab.designated_category:
                prolab.designated_category = base_prolab.designated_category
            if not prolab.team and base_prolab.team:
                prolab.team = base_prolab.team
            if not prolab.level and base_prolab.level:
                prolab.level = base_prolab.level
            if not prolab.new and base_prolab.new:
                prolab.new = base_prolab.new

        # Get progress
        try:
            prolab.progress = self.get_prolab_progress(prolab_id)
            prolab.ownership = prolab.progress.ownership
        except Exception:
            pass

        # Get flags
        try:
            prolab.flags = self.get_prolab_flags(prolab_id)
            prolab.total_flags = len(prolab.flags)
            prolab.flags_owned = sum(1 for f in prolab.flags if f.owned)
        except Exception:
            pass

        # Get machines
        try:
            prolab.machines = self.get_prolab_machines(prolab_id)
            prolab.total_machines = len(prolab.machines)
        except Exception:
            pass

        return prolab
