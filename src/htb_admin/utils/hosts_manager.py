"""Hosts file management utilities."""

import shutil
from datetime import datetime
from pathlib import Path

from htb_admin.config import load_config


class HostsManager:
    """Manager for /etc/hosts file operations."""

    def __init__(self):
        """Initialize hosts manager."""
        self.config = load_config()
        self.hosts_file = Path(self.config.hosts.hosts_file)
        self.backup_enabled = self.config.hosts.backup_enabled

    def _backup_hosts_file(self) -> Path:
        """
        Create a backup of the hosts file.

        Returns:
            Path to backup file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = self.hosts_file.parent / f"hosts.backup.{timestamp}"
        shutil.copy2(self.hosts_file, backup_file)
        return backup_file

    def _read_hosts_file(self) -> list[str]:
        """
        Read hosts file contents.

        Returns:
            List of lines in hosts file
        """
        if not self.hosts_file.exists():
            return []

        with open(self.hosts_file) as f:
            return f.readlines()

    def _write_hosts_file(self, lines: list[str]) -> None:
        """
        Write to hosts file.

        Args:
            lines: Lines to write
        """
        # Backup first if enabled
        if self.backup_enabled and self.hosts_file.exists():
            self._backup_hosts_file()

        with open(self.hosts_file, "w") as f:
            f.writelines(lines)

    def _is_htb_entry(self, line: str) -> bool:
        """
        Check if a line is an HTB-managed entry.

        Args:
            line: Line to check

        Returns:
            True if HTB entry
        """
        line = line.strip()
        if not line or line.startswith("#"):
            return False

        # Check if line contains .htb domain
        return ".htb" in line

    def add_entry(self, ip: str, hostname: str) -> bool:
        """
        Add an entry to the hosts file.

        If an entry with the same IP exists, the hostname is added to that line.
        Otherwise, a new line is created.

        Args:
            ip: IP address
            hostname: Hostname

        Returns:
            True if added successfully
        """
        # Normalize hostname to lowercase
        hostname = hostname.lower()

        # Ensure hostname ends with .htb if not already
        if not hostname.endswith(".htb"):
            hostname = f"{hostname}.htb"

        lines = self._read_hosts_file()
        found_ip_line = False
        updated = False

        # Look for existing entries
        for i, line in enumerate(lines):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            parts = line.split()
            if len(parts) < 2:
                continue

            line_ip = parts[0]

            # Check if this line has our IP
            if line_ip == ip and "# Added by htb-admin" in line:
                found_ip_line = True
                # Get all hostnames on this line (skip IP and comment)
                hostnames = []
                for part in parts[1:]:
                    if part == "#":
                        break
                    hostnames.append(part)

                # Check if hostname already exists on this line
                if hostname in hostnames:
                    # Already exists, nothing to do
                    return True

                # Add hostname to this line
                hostnames.append(hostname)

                # Sort hostnames: more specific (more dots) should come first
                # This ensures dc.lame.htb comes before lame.htb
                hostnames.sort(key=lambda h: h.count('.'), reverse=True)

                # Reconstruct the line with all hostnames
                new_line = f"{ip}\t{' '.join(hostnames)}  # Added by htb-admin\n"
                lines[i] = new_line
                updated = True
                break
            elif hostname in line and not line.strip().startswith("#"):
                # Hostname exists on a different IP line
                parts = line.split()
                if len(parts) >= 2 and parts[0] != ip:
                    # Remove from old IP and re-add to new IP
                    self.remove_entry(hostname)
                    return self.add_entry(ip, hostname)

        if not found_ip_line:
            # No existing line with this IP, create new one
            entry = f"{ip}\t{hostname}  # Added by htb-admin\n"
            lines.append(entry)
            updated = True

        if updated:
            try:
                self._write_hosts_file(lines)
                return True
            except PermissionError:
                raise PermissionError(
                    f"Permission denied writing to {self.hosts_file}. "
                    "Run with sudo/administrator privileges."
                )
            except Exception as e:
                raise Exception(f"Failed to update hosts file: {str(e)}")

        return True

    def remove_entry(self, hostname: str) -> bool:
        """
        Remove a hostname from the hosts file.

        If the hostname is on a line with multiple hostnames, only that hostname is removed.
        If it's the only hostname on the line, the entire line is removed.

        Args:
            hostname: Hostname to remove

        Returns:
            True if removed successfully
        """
        # Normalize hostname to lowercase
        hostname = hostname.lower()

        # Ensure hostname ends with .htb if not already
        if not hostname.endswith(".htb"):
            hostname = f"{hostname}.htb"

        lines = self._read_hosts_file()
        new_lines = []
        removed = False

        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                # Keep comment lines and empty lines
                new_lines.append(line)
                continue

            if hostname in line:
                parts = line.split()
                if len(parts) >= 2:
                    line_ip = parts[0]
                    # Get all hostnames (skip IP and comment)
                    hostnames = []
                    for part in parts[1:]:
                        if part == "#":
                            break
                        hostnames.append(part)

                    # Check if our hostname is in this line
                    if hostname in hostnames:
                        removed = True
                        # Remove the hostname
                        hostnames.remove(hostname)

                        # If there are still hostnames left, reconstruct the line
                        if hostnames:
                            new_line = f"{line_ip}\t{' '.join(hostnames)}  # Added by htb-admin\n"
                            new_lines.append(new_line)
                        # Otherwise, skip the line (remove it entirely)
                        continue

            # Keep lines that don't match
            new_lines.append(line)

        if removed:
            try:
                self._write_hosts_file(new_lines)
                return True
            except PermissionError:
                raise PermissionError(
                    f"Permission denied writing to {self.hosts_file}. "
                    "Run with sudo/administrator privileges."
                )
            except Exception as e:
                raise Exception(f"Failed to update hosts file: {str(e)}")

        return False

    def remove_all_for_machine(self, machine_name: str) -> bool:
        """
        Remove entire line for a machine (including all vhosts).

        Args:
            machine_name: Machine name (e.g., 'lame')

        Returns:
            True if removed successfully
        """
        # Normalize machine name to lowercase
        machine_name = machine_name.lower()
        base_hostname = f"{machine_name}.htb"

        lines = self._read_hosts_file()
        new_lines = []
        removed = False

        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                # Keep comment lines and empty lines
                new_lines.append(line)
                continue

            # Check if this line contains the base machine hostname
            if base_hostname in line and "# Added by htb-admin" in line:
                # This is the line for this machine, skip it (remove entire line)
                removed = True
                continue

            # Keep lines that don't match
            new_lines.append(line)

        if removed:
            try:
                self._write_hosts_file(new_lines)
                return True
            except PermissionError:
                raise PermissionError(
                    f"Permission denied writing to {self.hosts_file}. "
                    "Run with sudo/administrator privileges."
                )
            except Exception as e:
                raise Exception(f"Failed to update hosts file: {str(e)}")

        return False

    def list_htb_entries(self) -> list[tuple[str, str]]:
        """
        List all HTB entries in the hosts file.

        Returns:
            List of (ip, hostname) tuples
        """
        lines = self._read_hosts_file()
        entries = []

        for line in lines:
            if self._is_htb_entry(line):
                parts = line.split()
                if len(parts) >= 2:
                    ip = parts[0]
                    hostname = parts[1]
                    entries.append((ip, hostname))

        return entries

    def has_entry(self, hostname: str) -> bool:
        """
        Check if hostname exists in hosts file.

        Args:
            hostname: Hostname to check

        Returns:
            True if entry exists
        """
        # Normalize hostname to lowercase
        hostname = hostname.lower()

        if not hostname.endswith(".htb"):
            hostname = f"{hostname}.htb"

        lines = self._read_hosts_file()
        for line in lines:
            if hostname in line and not line.strip().startswith("#"):
                return True

        return False
