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
        # Re-execute with sudo -E to preserve environment variables
        # This allows access to the user's keyring and config files
        try:
            # Use sudo -E to preserve environment, especially HOME and DBUS_SESSION_BUS_ADDRESS
            # This enables the elevated process to access the user's keyring

            # Build environment dict with critical variables for keyring access
            env = os.environ.copy()

            # Ensure these are set for keyring access
            if "DBUS_SESSION_BUS_ADDRESS" not in env:
                # Try to get the user's D-Bus session address
                try:
                    uid = os.getuid()
                    env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path=/run/user/{uid}/bus"
                except Exception:
                    pass

            cmd = ["sudo", "-E", sys.executable] + sys.argv

            # Execute the elevated command with preserved environment
            result = subprocess.run(cmd, env=env)

            # Exit with the same code as the elevated process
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
                None,
                "runas",
                sys.executable,
                params,
                None,
                1  # SW_SHOWNORMAL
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
