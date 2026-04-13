"""VPN API endpoints."""

import os
import tempfile

from htb_admin.api.client import HTBClient
from htb_admin.models.vpn import VPNServer


class VPNAPI:
    """VPN API operations."""

    def __init__(self, client: HTBClient):
        """Initialize VPN API."""
        self.client = client

    def get_prolab_servers(self, prolab_id: int) -> tuple[VPNServer | None, list[VPNServer]]:
        """
        Get VPN servers for a specific prolab.

        Args:
            prolab_id: ProLab ID

        Returns:
            Tuple of (assigned_server, available_servers)
        """
        data = self.client.get(f"/connections/servers/prolab/{prolab_id}")

        assigned_server = None
        available_servers = []

        if "data" in data:
            inner_data = data["data"]
            assigned_data = inner_data.get("assigned")
            if assigned_data:
                assigned_server = self._parse_server(assigned_data)

            options = inner_data.get("options", {})
            if isinstance(options, dict):
                for _region, region_data in options.items():
                    if isinstance(region_data, dict):
                        for _server_type, type_data in region_data.items():
                            if isinstance(type_data, dict):
                                servers_dict = type_data.get("servers", {})
                                if isinstance(servers_dict, dict):
                                    for _server_id, server_data in servers_dict.items():
                                        server = self._parse_server(server_data)
                                        if server:
                                            available_servers.append(server)

        return assigned_server, available_servers

    def get_connections_overview(self) -> dict:
        """
        Get an overview of all current VPN connections and assigned servers.

        Returns:
            Raw data dict from /connections endpoint
        """
        return self.client.get("/connections").get("data", {})

    def get_ovpn_content(self, server_id: int, tcp: bool = False) -> bytes:
        """
        Switch to a server and return its OpenVPN configuration as raw bytes.

        Args:
            server_id: ID of the VPN server
            tcp: If True, download TCP variant instead of UDP

        Returns:
            Raw OVPN file bytes

        Raises:
            HTBAPIError: If download fails
        """
        self.switch_server(server_id)

        proto = "1" if tcp else "0"
        content = self.client.get_raw(f"/access/ovpnfile/{server_id}/{proto}")

        if not content or b"client" not in content[:100]:
            try:
                msg = content.decode("utf-8", errors="replace")
            except Exception:
                msg = "Unknown error"
            from htb_admin.api.client import HTBAPIError

            raise HTBAPIError(f"OVPN download failed: {msg[:200]}")

        return content

    def download_ovpn(self, server_id: int, path: str | None = None, tcp: bool = False) -> str:
        """
        Switch to a server and download its OpenVPN configuration file.

        Args:
            server_id: ID of the VPN server
            path: File path to save the OVPN file. If None, a temp file is created.
            tcp: If True, download TCP variant instead of UDP

        Returns:
            Path to the downloaded OVPN file

        Raises:
            HTBAPIError: If download fails
        """
        content = self.get_ovpn_content(server_id, tcp=tcp)

        if path is None:
            fd, path = tempfile.mkstemp(suffix=".ovpn")
            os.close(fd)

        with open(path, "wb") as f:
            f.write(content)

        return path

    def get_lab_servers(self) -> tuple[VPNServer | None, list[VPNServer]]:
        """
        Get VPN servers for labs (regular machines).

        Returns:
            Tuple of (assigned_server, available_servers)
        """
        return self._get_servers_for_product("labs")

    def get_release_arena_servers(self) -> tuple[VPNServer | None, list[VPNServer]]:
        """
        Get VPN servers for release arena (competitive).

        Returns:
            Tuple of (assigned_server, available_servers)
        """
        return self._get_servers_for_product("release_arena")

    def _get_servers_for_product(self, product: str) -> tuple[VPNServer | None, list[VPNServer]]:
        """
        Get VPN servers for a specific product.

        Args:
            product: Product type (labs, release_arena, etc.)

        Returns:
            Tuple of (assigned_server, available_servers)
        """
        data = self.client.get(f"/connections/servers?product={product}")

        assigned_server = None
        available_servers = []

        if "data" in data:
            inner_data = data["data"]

            # Parse assigned server
            # For labs: data["lab"]["assigned_server"]
            # For release_arena: data["assigned"]
            assigned_data = None
            if product == "labs" and "lab" in inner_data:
                assigned_data = inner_data["lab"].get("assigned_server")
            elif "assigned" in inner_data:
                assigned_data = inner_data["assigned"]

            if assigned_data:
                assigned_server = self._parse_server(assigned_data)

            # Parse available servers from the nested options structure
            # Structure: options -> region (EU/US/etc) -> server_type -> servers -> id -> server_data
            options = inner_data.get("options", {})
            if isinstance(options, dict):
                for _region, region_data in options.items():
                    if isinstance(region_data, dict):
                        for _server_type, type_data in region_data.items():
                            if isinstance(type_data, dict):
                                servers_dict = type_data.get("servers", {})
                                if isinstance(servers_dict, dict):
                                    for _server_id, server_data in servers_dict.items():
                                        server = self._parse_server(server_data)
                                        if server:
                                            available_servers.append(server)

        return assigned_server, available_servers

    def _parse_server(self, data: dict | None) -> VPNServer | None:
        """Parse a VPN server from API response data."""
        if not data or not isinstance(data, dict):
            return None

        try:
            return VPNServer(
                id=data.get("id", 0),
                friendly_name=data.get("friendly_name", data.get("name", "")),
                current_clients=data.get("current_clients", 0),
                location=data.get("location", ""),
                hostname=data.get("hostname"),
            )
        except Exception:
            return None

    def switch_server(self, server_id: int) -> VPNServer | None:
        """
        Switch to a different VPN server.

        Args:
            server_id: ID of the server to switch to

        Returns:
            The new server info if successful, None otherwise
        """
        data = self.client.post(f"/connections/servers/switch/{server_id}")

        if data.get("status") is True and "data" in data:
            return self._parse_server(data["data"])

        return None

    def get_assigned_server_id(self, product: str = "labs") -> int | None:
        """
        Get the currently assigned server ID for a product.

        Args:
            product: Product type (labs, release_arena, etc.)

        Returns:
            Server ID or None
        """
        assigned, _ = self._get_servers_for_product(product)
        return assigned.id if assigned else None

    def find_server_by_hostname(self, hostname: str, product: str = "labs") -> VPNServer | None:
        """
        Find a server by its hostname.

        Args:
            hostname: Server hostname (e.g., edge-us-free-1.hackthebox.eu)
            product: Product type to search in

        Returns:
            Matching VPNServer or None
        """
        _, servers = self._get_servers_for_product(product)

        # Normalize hostname for comparison
        hostname_lower = hostname.lower()

        for server in servers:
            # Direct hostname match
            if server.hostname and server.hostname.lower() == hostname_lower:
                return server

            # Try to match by parsing the hostname pattern
            # hostname: edge-us-free-1.hackthebox.eu
            # friendly_name: US Free 1
            if self._hostname_matches_server(hostname, server):
                return server

        return None

    def _hostname_matches_server(self, hostname: str, server: VPNServer) -> bool:
        """
        Check if a hostname matches a server by comparing parsed components.

        Args:
            hostname: Server hostname (e.g., edge-us-free-1.hackthebox.eu)
            server: VPNServer to compare against

        Returns:
            True if the hostname matches the server
        """
        from htb_admin.models.vpn import parse_server_from_hostname

        parsed = parse_server_from_hostname(hostname)
        if not parsed:
            return False

        # Parse server friendly name (e.g., "US Free 1" -> region=US, type=free, number=1)
        friendly = server.friendly_name.lower()

        # Check region match
        region = parsed["region"].lower()
        if region not in friendly:
            return False

        # Check type match (free, vip, dedivip, release, machines, etc.)
        server_type = parsed["type"].lower()
        type_matches = False

        # Direct type match
        if server_type in friendly:
            type_matches = True
        # Handle "dedivip" -> "vip+"
        elif server_type == "dedivip" and "vip+" in friendly:
            type_matches = True
        # Handle "release" -> "release arena"
        elif server_type == "release" and "release" in friendly:
            type_matches = True
        # Handle "free" -> "machines" (free tier uses "machines" name)
        elif server_type == "free" and "machines" in friendly and "vip" not in friendly:
            type_matches = True

        if not type_matches:
            return False

        # Check number match - must end with the number
        number = parsed["number"]
        if not friendly.endswith(number):
            return False

        return True

    def get_server_by_id(self, server_id: int) -> tuple[VPNServer | None, str | None]:
        """
        Find a server by its ID across all products.

        Args:
            server_id: Server ID to find

        Returns:
            Tuple of (VPNServer, product_type) or (None, None) if not found
        """
        # Check labs first (most common)
        for product in ("labs", "release_arena"):
            _, servers = self._get_servers_for_product(product)
            for server in servers:
                if server.id == server_id:
                    return server, product

        return None, None

    def get_product_for_server_id(self, server_id: int) -> str | None:
        """
        Determine the product type (labs, release_arena) for a server ID.

        Args:
            server_id: Server ID to check

        Returns:
            Product type string or None if not found
        """
        _, product = self.get_server_by_id(server_id)
        return product

    def ensure_server_for_hostname(self, hostname: str, product: str = "labs") -> bool:
        """
        Ensure the assigned server matches the given hostname.

        If the assigned server doesn't match, attempts to switch to the
        server that matches the hostname.

        Args:
            hostname: Server hostname the user is connected to
            product: Product type (labs, release_arena, etc.)

        Returns:
            True if the assigned server matches or was successfully switched,
            False if no matching server found or switch failed
        """
        assigned, _ = self._get_servers_for_product(product)

        # Check if already assigned to the correct server
        if assigned:
            if assigned.hostname and assigned.hostname.lower() == hostname.lower():
                return True
            if self._hostname_matches_server(hostname, assigned):
                return True

        # Need to find and switch to the correct server
        target_server = self.find_server_by_hostname(hostname, product)
        if not target_server:
            return False

        # Switch to the target server
        result = self.switch_server(target_server.id)
        return result is not None
