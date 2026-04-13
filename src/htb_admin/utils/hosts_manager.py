"""Hosts file management utilities."""

import ipaddress
import os
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from htb_admin.config import load_config

# Marker comment that identifies entries this tool is allowed to modify.
# Entries without this marker are considered user-managed and left alone.
MANAGED_MARKER = "# Added by htb-admin"

# Hostname character set: lowercase letters, digits, dot, hyphen.
# We do not accept anything that could break a hosts(5) line (whitespace, '#', '\n').
_HOSTNAME_RE = re.compile(r"^[a-z0-9]([a-z0-9.\-]*[a-z0-9])?$")


def _validate_ip(ip: str) -> str:
    """Validate an IP address (v4 or v6) and return its canonical form.

    Raises:
        ValueError: If ip is not a valid address.
    """
    return str(ipaddress.ip_address(ip))


def _validate_hostname(hostname: str) -> str:
    """Validate a hostname and return its lowercase form.

    Raises:
        ValueError: If hostname contains characters that would corrupt /etc/hosts.
    """
    h = hostname.strip().lower()
    if not h or len(h) > 253 or not _HOSTNAME_RE.match(h):
        raise ValueError(f"Invalid hostname: {hostname!r}")
    return h


class HostsManager:
    """Manager for /etc/hosts file operations."""

    def __init__(self):
        """Initialize hosts manager."""
        self.config = load_config()
        self.hosts_file = Path(self.config.hosts.hosts_file)
        self.backup_enabled = self.config.hosts.backup_enabled

    def _backup_hosts_file(self) -> Path:
        """Create a backup of the hosts file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = self.hosts_file.parent / f"hosts.backup.{timestamp}"
        shutil.copy2(self.hosts_file, backup_file)
        return backup_file

    def _read_hosts_file(self) -> list[str]:
        """Read hosts file contents."""
        if not self.hosts_file.exists():
            return []

        with open(self.hosts_file) as f:
            return f.readlines()

    def _write_hosts_file(self, lines: list[str]) -> None:
        """Write the hosts file atomically (write tmp + rename)."""
        if self.backup_enabled and self.hosts_file.exists():
            self._backup_hosts_file()

        # Write to a tempfile in the same directory so os.replace is atomic.
        target_dir = self.hosts_file.parent
        fd, tmp_path = tempfile.mkstemp(
            prefix=f".{self.hosts_file.name}.",
            suffix=".tmp",
            dir=str(target_dir),
        )
        try:
            # Preserve original mode (typical /etc/hosts is 0644)
            try:
                src_mode = self.hosts_file.stat().st_mode & 0o777
            except FileNotFoundError:
                src_mode = 0o644
            os.fchmod(fd, src_mode)

            with os.fdopen(fd, "w") as f:
                f.writelines(lines)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_path, self.hosts_file)
        except BaseException:
            # Clean up the tempfile on any failure (including KeyboardInterrupt).
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    @staticmethod
    def _is_managed_line(line: str) -> bool:
        """Check if a hosts line was added by htb-admin (carries our marker)."""
        return MANAGED_MARKER in line

    def _is_htb_entry(self, line: str) -> bool:
        """Check if a line is an HTB-managed entry."""
        line = line.strip()
        if not line or line.startswith("#"):
            return False
        return ".htb" in line

    @staticmethod
    def _line_hostnames(line: str) -> tuple[str | None, list[str]]:
        """Split a hosts line into (ip, [hostnames]). Stops at '#'.

        Returns (None, []) for blank/comment lines or malformed lines.
        """
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            return None, []
        parts = line.split()
        if len(parts) < 2:
            return None, []
        ip = parts[0]
        names: list[str] = []
        for part in parts[1:]:
            if part == "#" or part.startswith("#"):
                break
            names.append(part)
        return ip, names

    def add_entry(self, ip: str, hostname: str) -> bool:
        """Add (or update) a managed entry in the hosts file.

        - hostname is normalized to lowercase and given a `.htb` suffix if missing.
        - If a managed line exists with the same IP, the hostname is appended to it.
        - If the hostname currently lives on a different MANAGED line, that occurrence
          is removed before re-adding under the new IP.
        - User-managed lines (lines without the htb-admin marker) are left alone;
          a collision raises PermissionError-style error to surface the conflict.
        """
        ip = _validate_ip(ip)
        hostname = _validate_hostname(hostname if hostname.endswith(".htb")
                                      else f"{hostname.lower()}.htb")

        lines = self._read_hosts_file()

        # Detect whether the hostname is already on a non-managed line. If it is,
        # refuse to touch it — that is the user's data, not ours.
        for line in lines:
            line_ip, names = self._line_hostnames(line)
            if line_ip is None:
                continue
            if hostname in names and not self._is_managed_line(line):
                raise PermissionError(
                    f"Hostname {hostname!r} exists in {self.hosts_file} on a "
                    f"non-managed line and will not be modified by htb-admin. "
                    f"Remove it manually or move it to a line marked "
                    f"'{MANAGED_MARKER}'."
                )

        new_lines: list[str] = []
        appended = False

        for line in lines:
            line_ip, names = self._line_hostnames(line)
            if line_ip is None:
                new_lines.append(line)
                continue

            managed = self._is_managed_line(line)

            # Already on the right managed line with our IP? Make sure hostname is present.
            if managed and line_ip == ip:
                if hostname not in names:
                    names.append(hostname)
                # Sort: more specific (more dots) first, e.g. dc.lame.htb before lame.htb
                names.sort(key=lambda h: h.count("."), reverse=True)
                new_lines.append(self._format_managed_line(ip, names))
                appended = True
                continue

            # Hostname currently on a different managed IP line — drop it.
            if managed and hostname in names:
                names = [n for n in names if n != hostname]
                if names:
                    new_lines.append(self._format_managed_line(line_ip, names))
                # If empty, skip the line entirely.
                continue

            new_lines.append(line)

        if not appended:
            new_lines.append(self._format_managed_line(ip, [hostname]))

        try:
            self._write_hosts_file(new_lines)
        except PermissionError:
            raise PermissionError(
                f"Permission denied writing to {self.hosts_file}. "
                "Run with sudo/administrator privileges."
            )
        return True

    def remove_entry(self, hostname: str) -> bool:
        """Remove a hostname from MANAGED lines only.

        Lines without the htb-admin marker are left untouched.
        """
        hostname = _validate_hostname(hostname if hostname.endswith(".htb")
                                      else f"{hostname.lower()}.htb")

        lines = self._read_hosts_file()
        new_lines: list[str] = []
        removed = False

        for line in lines:
            line_ip, names = self._line_hostnames(line)
            if line_ip is None:
                new_lines.append(line)
                continue

            if not self._is_managed_line(line) or hostname not in names:
                new_lines.append(line)
                continue

            removed = True
            names = [n for n in names if n != hostname]
            if names:
                new_lines.append(self._format_managed_line(line_ip, names))
            # else: skip the line entirely

        if removed:
            try:
                self._write_hosts_file(new_lines)
                return True
            except PermissionError:
                raise PermissionError(
                    f"Permission denied writing to {self.hosts_file}. "
                    "Run with sudo/administrator privileges."
                )
        return False

    def remove_all_for_machine(self, machine_name: str) -> bool:
        """Remove every MANAGED line whose base hostname is <machine>.htb (incl. vhosts)."""
        machine_name = machine_name.strip().lower()
        base_hostname = _validate_hostname(f"{machine_name}.htb")

        lines = self._read_hosts_file()
        new_lines: list[str] = []
        removed = False

        for line in lines:
            line_ip, names = self._line_hostnames(line)
            if line_ip is None:
                new_lines.append(line)
                continue

            if not self._is_managed_line(line):
                new_lines.append(line)
                continue

            # Match hostnames that are exactly base_hostname or end with .base_hostname.
            suffix = f".{base_hostname}"
            if any(n == base_hostname or n.endswith(suffix) for n in names):
                removed = True
                continue  # drop the line entirely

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
        return False

    def list_htb_entries(self) -> list[tuple[str, str]]:
        """List all HTB entries in the hosts file."""
        entries = []
        for line in self._read_hosts_file():
            if not self._is_htb_entry(line):
                continue
            line_ip, names = self._line_hostnames(line)
            if line_ip is None or not names:
                continue
            entries.append((line_ip, names[0]))
        return entries

    def has_entry(self, hostname: str) -> bool:
        """Check if hostname exists as an exact hostname token in the hosts file."""
        hostname = _validate_hostname(hostname if hostname.endswith(".htb")
                                      else f"{hostname.lower()}.htb")

        for line in self._read_hosts_file():
            _, names = self._line_hostnames(line)
            if hostname in names:
                return True
        return False

    @staticmethod
    def _format_managed_line(ip: str, hostnames: list[str]) -> str:
        """Format a single managed line, sorted with more-specific names first."""
        # Defensive: validate every component before composing the line so a
        # malicious hostname/ip cannot inject extra hosts entries via newlines.
        ip = _validate_ip(ip)
        hostnames = [_validate_hostname(h) for h in hostnames]
        hostnames.sort(key=lambda h: h.count("."), reverse=True)
        return f"{ip}\t{' '.join(hostnames)}  {MANAGED_MARKER}\n"
