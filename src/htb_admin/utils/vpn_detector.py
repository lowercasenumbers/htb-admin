"""VPN connection detection utilities."""

import re
import subprocess
from pathlib import Path

from htb_admin.models.vpn import parse_server_from_hostname


class VPNConnection:
    """Information about the currently connected VPN."""

    def __init__(
        self,
        is_connected: bool = False,
        hostname: str | None = None,
        config_file: str | None = None,
        interface: str | None = None,
        local_ip: str | None = None,
        product: str | None = None,
    ):
        self.is_connected = is_connected
        self.hostname = hostname
        self.config_file = config_file
        self.interface = interface
        self.local_ip = local_ip
        self.product = product  # labs, release_arena, pro_labs, etc.

    @property
    def server_info(self) -> dict[str, str] | None:
        """Parse server info from hostname."""
        return parse_server_from_hostname(self.hostname) if self.hostname else None


def detect_vpn_connection() -> VPNConnection:
    """
    Detect the currently active HTB VPN connection.

    Returns:
        VPNConnection with connection details
    """
    # Check if tun interface exists
    interface, local_ip = _get_tun_interface()
    if not interface:
        return VPNConnection(is_connected=False)

    # Try to find the OpenVPN process and its config
    config_file = _get_openvpn_config()
    if not config_file:
        # VPN is connected but we can't determine the server
        return VPNConnection(
            is_connected=True,
            interface=interface,
            local_ip=local_ip,
        )

    # Parse the config file to get the remote server
    hostname = _parse_remote_from_config(config_file)

    # Determine product type - prefer hostname-based detection as it's more reliable
    # The hostname contains the actual server type (e.g., "release" vs "free")
    product = _detect_product_from_hostname(hostname)
    if not product:
        # Fall back to config filename-based detection
        product = _detect_product_from_config(config_file)

    return VPNConnection(
        is_connected=True,
        hostname=hostname,
        config_file=config_file,
        interface=interface,
        local_ip=local_ip,
        product=product,
    )


def _get_tun_interface() -> tuple[str | None, str | None]:
    """
    Get the active tun interface and its IP.

    Returns:
        Tuple of (interface_name, ip_address) or (None, None)
    """
    try:
        result = subprocess.run(
            ["ip", "addr", "show"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return None, None

        # Parse output for tun interfaces
        current_interface = None
        for line in result.stdout.splitlines():
            # Match interface line: "13: tun0: <...>"
            interface_match = re.match(r"^\d+:\s+(tun\d+):", line)
            if interface_match:
                current_interface = interface_match.group(1)
                continue

            # Match inet line: "    inet 10.10.14.49/23 ..."
            if current_interface:
                inet_match = re.match(r"^\s+inet\s+(\d+\.\d+\.\d+\.\d+)", line)
                if inet_match:
                    return current_interface, inet_match.group(1)

        return None, None

    except Exception:
        return None, None


def _get_openvpn_config() -> str | None:
    """
    Get the config file path from running OpenVPN process.

    Returns:
        Config file path or None
    """
    try:
        # Find openvpn processes
        result = subprocess.run(
            ["pgrep", "-a", "openvpn"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return None

        # Parse process list for config file
        for line in result.stdout.splitlines():
            # Look for .ovpn file in command line
            match = re.search(r"(\S+\.ovpn)", line)
            if match:
                return match.group(1)

        return None

    except Exception:
        return None


def _parse_remote_from_config(config_path: str) -> str | None:
    """
    Parse the remote server hostname from an OpenVPN config file.

    Args:
        config_path: Path to the .ovpn file

    Returns:
        Remote server hostname or None
    """
    try:
        # Try to find the config file
        path = Path(config_path)

        # If not absolute, search common locations plus any user-configured ones.
        if not path.is_absolute():
            search_paths = [
                Path.cwd() / config_path,
                Path.home() / config_path,
                Path("/etc/openvpn") / config_path,
            ]
            try:
                from htb_admin.config import load_config

                extra = load_config().preferences.vpn_search_paths or []
                for d in extra:
                    search_paths.append(Path(d).expanduser() / config_path)
            except Exception:
                pass

            for search_path in search_paths:
                if search_path.exists():
                    path = search_path
                    break

        if not path.exists():
            return None

        # Read and parse the config
        content = path.read_text()
        for line in content.splitlines():
            # Match: "remote edge-us-release-1.hackthebox.eu 1337"
            match = re.match(r"^remote\s+(\S+)", line)
            if match:
                return match.group(1)

        return None

    except Exception:
        return None


def _detect_product_from_hostname(hostname: str | None) -> str | None:
    """
    Detect the HTB product type from the VPN server hostname.

    This is more reliable than config filename detection because the
    hostname directly indicates the server type.

    Args:
        hostname: VPN server hostname (e.g., edge-us-release-1.hackthebox.eu)

    Returns:
        Product type (labs, release_arena, etc.) or None
    """
    if not hostname:
        return None

    hostname_lower = hostname.lower()

    # Parse server info from hostname to get the type
    server_info = parse_server_from_hostname(hostname)
    if server_info:
        server_type = server_info.get("type", "").lower()
        if server_type == "release":
            return "release_arena"
        elif server_type in ("free", "vip"):
            return "labs"

    # Fallback: check for keywords in hostname
    if "release" in hostname_lower:
        return "release_arena"
    elif "competitive" in hostname_lower:
        return "release_arena"
    elif "free" in hostname_lower or "vip" in hostname_lower:
        return "labs"

    return None


def _detect_product_from_config(config_path: str) -> str | None:
    """
    Detect the HTB product type from the config filename.

    Args:
        config_path: Path to the .ovpn file

    Returns:
        Product type (labs, release_arena, pro_labs, etc.) or None
    """
    filename = Path(config_path).name.lower()

    # Map filename patterns to product types
    if filename.startswith("competitive"):
        return "release_arena"
    elif filename.startswith("lab_") or filename.startswith("labs_"):
        return "labs"
    elif filename.startswith("machines_"):
        return "labs"
    elif filename.startswith("pro_lab"):
        return "pro_labs"
    elif filename.startswith("academy"):
        return "academy"
    elif filename.startswith("fortress"):
        return "fortress"
    elif filename.startswith("endgame"):
        return "endgame"

    return None
