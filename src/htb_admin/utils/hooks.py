"""Hook execution utilities.

Hooks are user-defined shell commands run at lifecycle events:
  post_spawn  — after a machine is spawned and an IP is assigned
  pre_stop    — before a machine is stopped
  post_submit — after a flag is accepted

The following environment variables are always set when a hook runs:
  HTB_MACHINE_NAME        Machine name (e.g. "Lame")
  HTB_MACHINE_IP          Machine IP (e.g. "10.10.11.42", may be empty)
  HTB_HOSTNAME            .htb hostname (e.g. "lame.htb")
  HTB_MACHINE_OS          OS string (e.g. "Linux")
  HTB_MACHINE_DIFFICULTY  Difficulty string (e.g. "Easy")

post_submit also sets:
  HTB_FLAG                The flag that was accepted
"""

import os
import subprocess

from htb_admin.utils.formatters import print_debug, print_error, print_info, print_warning


def run_hook(
    command: str,
    env_vars: dict[str, str],
    timeout: int = 300,
    hook_name: str = "hook",
) -> bool:
    """Run a hook command with extra environment variables.

    Args:
        command: Shell command string to execute.
        env_vars: Variables merged on top of the current environment.
        timeout: Seconds before the hook is killed (default: 300).
        hook_name: Label used in log/error messages.

    Returns:
        True if the hook exited with code 0, False otherwise.
        Hook failures are reported as warnings — they never abort the
        main command.
    """
    env = {**os.environ, **{k: str(v) for k, v in env_vars.items()}}

    print_info(f"Running {hook_name}: {command}")
    print_debug(f"{hook_name} env: {env_vars}")

    try:
        result = subprocess.run(
            command,
            shell=True,  # noqa: S602  intentional: user-configured command
            env=env,
            timeout=timeout,
        )
        if result.returncode != 0:
            print_warning(f"{hook_name} exited with code {result.returncode}")
            return False
        return True
    except subprocess.TimeoutExpired:
        print_error(f"{hook_name} timed out after {timeout}s")
        return False
    except Exception as e:
        print_error(f"{hook_name} failed: {e}")
        return False


def build_machine_env(
    machine_name: str,
    machine_ip: str = "",
    machine_os: str = "",
    machine_difficulty: str = "",
) -> dict[str, str]:
    """Build the standard HTB_* environment dict for a machine hook."""
    return {
        "HTB_MACHINE_NAME": machine_name,
        "HTB_MACHINE_IP": machine_ip,
        "HTB_HOSTNAME": f"{machine_name.lower()}.htb",
        "HTB_MACHINE_OS": machine_os,
        "HTB_MACHINE_DIFFICULTY": machine_difficulty,
    }
