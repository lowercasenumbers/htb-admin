"""Permissions and privilege checking utilities."""

import os
import platform
import subprocess
import sys


def has_root_permissions() -> bool:
    """
    Check if the current process has root/administrator permissions.

    Returns:
        True if running with elevated privileges, False otherwise
    """
    system = platform.system()

    if system in ("Linux", "Darwin"):  # Unix-like systems
        return os.geteuid() == 0
    elif system == "Windows":
        try:
            import ctypes

            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    else:
        return False


def can_modify_hosts_file() -> bool:
    """
    Check if we can modify the hosts file.

    Returns:
        True if hosts file is writable, False otherwise
    """
    system = platform.system()

    if system in ("Linux", "Darwin"):
        hosts_file = "/etc/hosts"
    elif system == "Windows":
        hosts_file = r"C:\Windows\System32\drivers\etc\hosts"
    else:
        return False

    # Check if we have root permissions
    if has_root_permissions():
        return True

    # Check if the file is writable (unlikely without root)
    try:
        return os.access(hosts_file, os.W_OK)
    except Exception:
        return False


def _build_sudo_env() -> dict:
    """Build an environment dict suitable for sudo -E subprocess calls."""
    env = os.environ.copy()
    if "DBUS_SESSION_BUS_ADDRESS" not in env:
        try:
            uid = os.getuid()
            env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path=/run/user/{uid}/bus"
        except Exception:
            pass
    return env


def run_elevated(extra_args: list[str]) -> int:
    """Re-run the current command with extra_args appended, under sudo.

    Unlike elevate_privileges(), this function RETURNS to the caller after
    the elevated subprocess exits.  Use this when you need to do privileged
    work (e.g. write /etc/hosts) and then continue in the original process.

    Args:
        extra_args: Arguments appended to sys.argv for the elevated child.

    Returns:
        The exit code of the elevated subprocess.
    """
    system = platform.system()

    if system in ("Linux", "Darwin"):
        try:
            env = _build_sudo_env()
            cmd = ["sudo", "-E", sys.executable] + sys.argv + extra_args
            result = subprocess.run(cmd, env=env)
            return result.returncode
        except KeyboardInterrupt:
            return 130
        except Exception as e:
            print(f"Failed to elevate privileges: {e}", file=sys.stderr)
            return 1
    else:
        # Windows / unsupported: fall back to full elevation (exits)
        elevate_privileges()
        return 0  # unreachable


def elevate_privileges() -> None:
    """
    Re-execute the current command with elevated privileges.

    This function will:
    - On Linux/macOS: Re-run the script with sudo -E (preserving environment)
    - On Windows: Re-run the script with admin privileges via UAC
    - Exit the current non-privileged process after launching the elevated one

    The -E flag preserves environment variables including HOME, which allows
    the elevated process to access the user's config directory and keyring.
    """
    system = platform.system()

    if system in ("Linux", "Darwin"):
        try:
            env = _build_sudo_env()
            cmd = ["sudo", "-E", sys.executable] + sys.argv
            result = subprocess.run(cmd, env=env)
            sys.exit(result.returncode)

        except KeyboardInterrupt:
            sys.exit(130)  # Standard exit code for SIGINT
        except Exception as e:
            print(f"Failed to elevate privileges: {e}", file=sys.stderr)
            sys.exit(1)

    elif system == "Windows":
        # Re-execute with Windows UAC elevation
        try:
            import ctypes

            # Check if already admin
            if ctypes.windll.shell32.IsUserAnAdmin():
                return

            # Reconstruct the command line
            params = " ".join([f'"{arg}"' if " " in arg else arg for arg in sys.argv[1:]])

            # Use ShellExecute with "runas" to trigger UAC
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, params, None, 1  # SW_SHOWNORMAL
            )

            # If ShellExecute succeeded, exit this process
            if ret > 32:  # Success
                sys.exit(0)
            else:
                print("Failed to elevate privileges", file=sys.stderr)
                sys.exit(1)

        except Exception as e:
            print(f"Failed to elevate privileges: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        print(f"Privilege elevation not supported on {system}", file=sys.stderr)
        sys.exit(1)
