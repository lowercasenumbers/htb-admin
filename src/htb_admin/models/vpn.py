"""VPN server data models."""

from pydantic import BaseModel, ConfigDict


class VPNServer(BaseModel):
    """VPN server model representing an HTB VPN server."""

    model_config = ConfigDict(extra='ignore')

    id: int
    friendly_name: str
    current_clients: int = 0
    location: str = ""
    # Hostname pattern: edge-<region>-<type>-<number>.hackthebox.eu
    hostname: str | None = None


class VPNConnectionInfo(BaseModel):
    """VPN connection information for a product (labs, release_arena, etc.)."""

    model_config = ConfigDict(extra='ignore')

    # The server assigned to the user's account (where machines spawn)
    assigned_server: VPNServer | None = None
    # Available servers the user can switch to
    available_servers: list[VPNServer] = []
    # Whether the user has an active VPN connection (detected locally)
    is_connected: bool = False
    # The server the user is actually connected to (detected from local VPN)
    connected_server: VPNServer | None = None


# Known VPN server ID mappings (from HTB API documentation)
# These map server IDs to their hostnames for detection
VPN_SERVER_HOSTNAMES = {
    # Labs - Free servers
    1: "edge-eu-free-1.hackthebox.eu",
    201: "edge-eu-free-2.hackthebox.eu",
    253: "edge-eu-free-3.hackthebox.eu",
    113: "edge-us-free-1.hackthebox.eu",
    202: "edge-us-free-2.hackthebox.eu",
    254: "edge-us-free-3.hackthebox.eu",
    177: "edge-au-free-1.hackthebox.eu",
    251: "edge-sg-free-1.hackthebox.eu",
    # VIP servers (IDs may vary)
    # Release Arena servers use different naming: edge-<region>-release-<number>
}

# Reverse mapping: hostname to server ID
HOSTNAME_TO_SERVER_ID = {v: k for k, v in VPN_SERVER_HOSTNAMES.items()}


def parse_server_from_hostname(hostname: str) -> dict[str, str] | None:
    """
    Parse server info from hostname.

    Args:
        hostname: Server hostname (e.g., edge-us-release-1.hackthebox.eu)

    Returns:
        Dict with region, type, number or None if parsing fails
    """
    if not hostname or not hostname.startswith("edge-"):
        return None

    try:
        # Remove domain suffix
        parts = hostname.replace(".hackthebox.eu", "").split("-")
        if len(parts) >= 4:
            # edge-<region>-<type>-<number>
            return {
                "region": parts[1].upper(),
                "type": parts[2],
                "number": parts[3],
            }
    except Exception:
        pass

    return None
