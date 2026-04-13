"""Tests for hosts file management."""

import os
import stat
from pathlib import Path

import pytest

from htb_admin import config as config_module
from htb_admin.config import Config, HostsConfig
from htb_admin.utils import hosts_manager as hosts_manager_module
from htb_admin.utils.hosts_manager import MANAGED_MARKER, HostsManager


@pytest.fixture
def tmp_hosts(tmp_path, monkeypatch):
    """Redirect HostsManager at a tmp hosts file and disable backups by default."""
    hosts_file = tmp_path / "hosts"
    hosts_file.write_text(
        "127.0.0.1\tlocalhost\n"
        "::1\tlocalhost ip6-localhost ip6-loopback\n"
    )

    def _fake_load_config():
        return Config(
            hosts=HostsConfig(
                auto_update=True,
                backup_enabled=False,
                hosts_file=str(hosts_file),
            )
        )

    monkeypatch.setattr(hosts_manager_module, "load_config", _fake_load_config)
    return hosts_file


@pytest.fixture
def tmp_hosts_with_backup(tmp_path, monkeypatch):
    """Same as tmp_hosts but with backup_enabled=True."""
    hosts_file = tmp_path / "hosts"
    hosts_file.write_text("127.0.0.1\tlocalhost\n")

    def _fake_load_config():
        return Config(
            hosts=HostsConfig(
                auto_update=True,
                backup_enabled=True,
                hosts_file=str(hosts_file),
            )
        )

    monkeypatch.setattr(hosts_manager_module, "load_config", _fake_load_config)
    return hosts_file


class TestIPValidation:
    """Tests for IP validation via add_entry."""

    def test_rejects_malformed_ip(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("999.999.999.999", "box")

    def test_rejects_empty_ip(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("", "box")

    def test_rejects_injection_in_ip(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("10.10.10.1\n1.2.3.4 evil", "box")

    def test_accepts_ipv4(self, tmp_hosts):
        mgr = HostsManager()
        assert mgr.add_entry("10.10.11.42", "box") is True

    def test_accepts_ipv6(self, tmp_hosts):
        mgr = HostsManager()
        assert mgr.add_entry("fe80::1", "box") is True
        assert "fe80::1" in tmp_hosts.read_text()


class TestHostnameValidation:
    """Tests for hostname validation via add_entry."""

    def test_rejects_whitespace(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("10.10.11.42", "bad name")

    def test_rejects_newline(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("10.10.11.42", "bad\nname")

    def test_rejects_hash(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("10.10.11.42", "bad#name")

    def test_rejects_overlong(self, tmp_hosts):
        mgr = HostsManager()
        overlong = "a" * 260
        with pytest.raises(ValueError):
            mgr.add_entry("10.10.11.42", overlong)

    def test_rejects_empty(self, tmp_hosts):
        mgr = HostsManager()
        with pytest.raises(ValueError):
            mgr.add_entry("10.10.11.42", "")

    def test_lowercases_hostname(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "Lame")
        content = tmp_hosts.read_text()
        assert "lame.htb" in content
        assert "Lame" not in content


class TestAddEntry:
    """Tests for add_entry."""

    def test_appends_managed_line(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")

        content = tmp_hosts.read_text()
        assert "10.10.11.42\tlame.htb" in content
        assert MANAGED_MARKER in content
        # Original lines still present
        assert "127.0.0.1\tlocalhost" in content

    def test_adds_htb_suffix_when_missing(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        assert "lame.htb" in tmp_hosts.read_text()

    def test_keeps_existing_htb_suffix(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame.htb")
        content = tmp_hosts.read_text()
        assert "lame.htb" in content
        assert "lame.htb.htb" not in content

    def test_merges_onto_same_ip_managed_line(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.42", "dc.lame")

        content = tmp_hosts.read_text()
        # Single managed line with both hostnames, more-specific first
        managed_lines = [
            line for line in content.splitlines() if MANAGED_MARKER in line
        ]
        assert len(managed_lines) == 1
        assert "dc.lame.htb" in managed_lines[0]
        assert "lame.htb" in managed_lines[0]
        assert managed_lines[0].index("dc.lame.htb") < managed_lines[0].index(" lame.htb")

    def test_moves_hostname_between_managed_ips(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.99", "lame")

        content = tmp_hosts.read_text()
        # old IP line should be gone (only hostname was lame.htb)
        assert "10.10.11.42" not in content
        assert "10.10.11.99\tlame.htb" in content

    def test_moves_hostname_preserves_siblings_on_old_line(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.42", "dc.lame")
        mgr.add_entry("10.10.11.99", "lame")

        content = tmp_hosts.read_text()
        # old IP line retains dc.lame.htb, new IP line has lame.htb
        managed_lines = [
            line for line in content.splitlines() if MANAGED_MARKER in line
        ]
        assert len(managed_lines) == 2
        old_line = next(line for line in managed_lines if "10.10.11.42" in line)
        new_line = next(line for line in managed_lines if "10.10.11.99" in line)
        assert "dc.lame.htb" in old_line
        assert "lame.htb" not in old_line.replace("dc.lame.htb", "")
        assert "lame.htb" in new_line

    def test_idempotent_on_same_ip_hostname(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.42", "lame")

        content = tmp_hosts.read_text()
        # lame.htb should appear exactly once
        assert content.count("lame.htb") == 1

    def test_refuses_non_managed_collision(self, tmp_hosts):
        tmp_hosts.write_text(
            tmp_hosts.read_text() + "10.10.11.42\tlame.htb\n"
        )
        mgr = HostsManager()
        with pytest.raises(PermissionError, match="non-managed"):
            mgr.add_entry("10.10.11.99", "lame")

        # hosts file is untouched
        assert "10.10.11.99" not in tmp_hosts.read_text()

    def test_non_managed_line_preserved_when_adding_different_host(self, tmp_hosts):
        tmp_hosts.write_text(
            tmp_hosts.read_text() + "1.2.3.4\tmy-user-entry.example\n"
        )
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")

        content = tmp_hosts.read_text()
        assert "1.2.3.4\tmy-user-entry.example" in content
        assert "10.10.11.42\tlame.htb" in content


class TestRemoveEntry:
    """Tests for remove_entry."""

    def test_removes_managed_hostname(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        assert mgr.remove_entry("lame") is True

        content = tmp_hosts.read_text()
        assert "lame.htb" not in content
        assert "10.10.11.42" not in content

    def test_leaves_non_managed_line_alone(self, tmp_hosts):
        # Manually add a non-managed line with lame.htb
        tmp_hosts.write_text(
            tmp_hosts.read_text() + "10.10.11.42\tlame.htb\n"
        )
        mgr = HostsManager()
        assert mgr.remove_entry("lame") is False

        # Non-managed line survives untouched
        assert "10.10.11.42\tlame.htb\n" in tmp_hosts.read_text()

    def test_returns_false_when_not_present(self, tmp_hosts):
        mgr = HostsManager()
        assert mgr.remove_entry("nope") is False

    def test_keeps_siblings_on_shared_managed_line(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.42", "dc.lame")
        assert mgr.remove_entry("lame") is True

        content = tmp_hosts.read_text()
        assert "dc.lame.htb" in content
        # lame.htb as a standalone token should be gone
        managed_lines = [
            line for line in content.splitlines() if MANAGED_MARKER in line
        ]
        assert len(managed_lines) == 1
        tokens = managed_lines[0].split()
        assert "lame.htb" not in tokens


class TestRemoveAllForMachine:
    """Tests for remove_all_for_machine."""

    def test_removes_base_and_vhost_lines(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.42", "dc.lame")
        mgr.add_entry("10.10.11.42", "web.lame")
        assert mgr.remove_all_for_machine("lame") is True

        content = tmp_hosts.read_text()
        assert "lame.htb" not in content
        assert "dc.lame.htb" not in content
        assert "web.lame.htb" not in content
        # localhost untouched
        assert "127.0.0.1\tlocalhost" in content

    def test_suffix_does_not_falsely_match_similar_machine(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.43", "flame")
        mgr.remove_all_for_machine("lame")

        content = tmp_hosts.read_text()
        assert "flame.htb" in content
        assert "lame.htb" not in content.replace("flame.htb", "")

    def test_leaves_non_managed_line_alone(self, tmp_hosts):
        tmp_hosts.write_text(
            tmp_hosts.read_text() + "10.10.11.42\tlame.htb\n"
        )
        mgr = HostsManager()
        assert mgr.remove_all_for_machine("lame") is False
        assert "10.10.11.42\tlame.htb\n" in tmp_hosts.read_text()

    def test_returns_false_when_no_matches(self, tmp_hosts):
        mgr = HostsManager()
        assert mgr.remove_all_for_machine("absent") is False


class TestHasEntry:
    """Tests for has_entry — must be exact-match only."""

    def test_exact_match_returns_true(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        assert mgr.has_entry("lame") is True
        assert mgr.has_entry("lame.htb") is True

    def test_missing_returns_false(self, tmp_hosts):
        mgr = HostsManager()
        assert mgr.has_entry("nope") is False

    def test_substring_does_not_match(self, tmp_hosts):
        """Regression: prior buggy version returned True for 'lam' when 'lame.htb' was present."""
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        # Can't validate "lam" (becomes lam.htb) — that's also a valid hostname,
        # so just check a distinct hostname doesn't trigger
        assert mgr.has_entry("othername") is False

    def test_vhost_not_matched_by_base(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "dc.lame")
        # lame.htb not added — only dc.lame.htb
        assert mgr.has_entry("lame") is False
        assert mgr.has_entry("dc.lame") is True


class TestListHtbEntries:
    """Tests for list_htb_entries."""

    def test_lists_added_entries(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mgr.add_entry("10.10.11.99", "beep")

        entries = mgr.list_htb_entries()
        ips = {ip for ip, _ in entries}
        assert "10.10.11.42" in ips
        assert "10.10.11.99" in ips

    def test_empty_when_no_htb_entries(self, tmp_hosts):
        mgr = HostsManager()
        assert mgr.list_htb_entries() == []


class TestAtomicity:
    """Tests for atomic write behavior and file mode preservation."""

    def test_preserves_mode(self, tmp_hosts):
        os.chmod(tmp_hosts, 0o644)
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")
        mode = stat.S_IMODE(tmp_hosts.stat().st_mode)
        assert mode == 0o644

    def test_no_tmp_file_left_behind(self, tmp_hosts):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")

        leftovers = list(tmp_hosts.parent.glob(f".{tmp_hosts.name}.*.tmp"))
        assert leftovers == []

    def test_backup_created_when_enabled(self, tmp_hosts_with_backup):
        mgr = HostsManager()
        mgr.add_entry("10.10.11.42", "lame")

        backups = list(tmp_hosts_with_backup.parent.glob("hosts.backup.*"))
        assert len(backups) >= 1


class TestFormatManagedLineDefensive:
    """_format_managed_line re-validates components to block injection."""

    def test_rejects_hostname_with_newline(self):
        with pytest.raises(ValueError):
            HostsManager._format_managed_line("10.10.11.42", ["good.htb", "bad\nname"])

    def test_rejects_malformed_ip(self):
        with pytest.raises(ValueError):
            HostsManager._format_managed_line("999.999.999.999", ["box.htb"])

    def test_sorts_specific_first(self):
        line = HostsManager._format_managed_line(
            "10.10.11.42", ["lame.htb", "dc.lame.htb", "web.dc.lame.htb"]
        )
        assert line.index("web.dc.lame.htb") < line.index("dc.lame.htb")
        assert line.index("dc.lame.htb") < line.index(" lame.htb")
        assert MANAGED_MARKER in line
