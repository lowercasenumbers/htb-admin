"""Machine management commands."""

import json

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.api.machines import MachineAPI
from htb_admin.config import load_config
from htb_admin.utils.formatters import (
    print_debug,
    print_error,
    print_info,
    print_machine_table,
    print_success,
    print_warning,
)
from htb_admin.utils.hosts_manager import HostsManager

console = Console()
app = typer.Typer(
    help="Machine management commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)

# Sub-apps for hosts and vhost
hosts_app = typer.Typer(
    help="Hosts file management",
    context_settings={"help_option_names": ["-h", "--help"]},
)
vhost_app = typer.Typer(
    help="Virtual host management",
    context_settings={"help_option_names": ["-h", "--help"]},
)

app.add_typer(hosts_app, name="hosts")
app.add_typer(vhost_app, name="vhost")


def _check_vpn_mismatch(
    machine_vpn_server_id: int | None, machine_name: str, client: HTBClient | None = None
) -> None:
    """
    Check if the user is connected to a VPN.
    With dedispawn, machines use dedicated instances so VPN server
    mismatches are no longer an issue - just verify connectivity.
    """
    if not machine_vpn_server_id:
        return

    _check_vpn_connected(machine_name)


def _check_vpn_connected(machine_name: str) -> bool:
    """
    Verify VPN connectivity before spawning a machine.
    Returns True if connected (or detection fails), False if no VPN detected.
    """
    print_debug(f"Checking VPN connectivity for machine '{machine_name}'...")
    try:
        from htb_admin.utils.vpn_detector import detect_vpn_connection

        vpn_connection = detect_vpn_connection()

        if not vpn_connection.is_connected:
            print_debug("VPN check result: NOT connected")
            print_error(
                f"No VPN connection detected. You need an active VPN connection "
                f"to access machine '{machine_name}'."
            )
            return False

        print_debug(
            f"VPN check result: connected (interface={getattr(vpn_connection, 'interface', 'unknown')}, ip={getattr(vpn_connection, 'ip', 'unknown')})"
        )

    except Exception as e:
        # Don't fail if VPN detection fails - assume connected
        print_debug(f"VPN detection failed (assuming connected): {e}")

    return True


@app.command(name="start")
def start(
    ctx: typer.Context,
    machine_name: str | None = typer.Argument(
        None, help="Machine name to start (optional if --release is used)"
    ),
    wait_release: bool = typer.Option(
        False,
        "--release",
        help="Target the upcoming release: auto-detect the unreleased machine and wait for its release time",
    ),
    _wait_release_deprecated: bool = typer.Option(False, "--wait-release", hidden=True, help=""),
    release_time: str | None = typer.Option(
        None, "--release-time", help="Manual release time override"
    ),
    no_hosts: bool = typer.Option(False, "--no-hosts", help="Don't update hosts file"),
    no_vpn_check: bool = typer.Option(False, "--no-vpn-check", help="Skip VPN connectivity check"),
    run_hook: str | None = typer.Option(
        None,
        "--run",
        "--run-hook",
        help="Command to run once the machine IP is ready (e.g. 'rustscan -a $HTB_MACHINE_IP'). "
        "Sets HTB_MACHINE_IP, HTB_HOSTNAME, HTB_MACHINE_NAME, HTB_MACHINE_OS, HTB_MACHINE_DIFFICULTY.",
    ),
    daemon: bool = typer.Option(False, "--daemon", help="Run in background"),
    max_retries: int = typer.Option(50, "--max-retries", help="Maximum retries to wait for IP"),
    retry_delay: float = typer.Option(
        3.0, "--retry-delay", help="Delay between retries in seconds"
    ),
    _post_start_ip: str | None = typer.Option(
        None, "--_post_start_ip", hidden=True, help="Internal: IP from pre-elevation"
    ),
    _post_start_name: str | None = typer.Option(
        None, "--_post_start_name", hidden=True, help="Internal: machine name from pre-elevation"
    ),
) -> None:
    """Start a machine instance."""
    if _wait_release_deprecated:
        print_warning("--wait-release is deprecated; use --release instead.")
        wait_release = True

    from htb_admin.utils.permissions import has_root_permissions, run_elevated

    config = load_config()
    print_debug(
        f"Config loaded: api_url={config.api.base_url}, timeout={config.api.timeout}, hosts_auto_update={config.hosts.auto_update}"
    )
    print_debug(
        f"Parameters: machine_name={machine_name}, wait_release={wait_release}, release_time={release_time}, no_hosts={no_hosts}, no_vpn_check={no_vpn_check}, daemon={daemon}, max_retries={max_retries}, retry_delay={retry_delay}"
    )

    # Handle post-start elevation mode (when called with sudo after getting IP)
    if _post_start_ip and _post_start_name:
        if not has_root_permissions():
            print_error("Internal error: post-start mode requires root")
            raise typer.Exit(1)

        try:
            hosts_mgr = HostsManager()
            hosts_mgr.add_entry(_post_start_ip, _post_start_name)
            print_success(f"Added to hosts file: {_post_start_ip} {_post_start_name.lower()}.htb")
        except Exception as e:
            print_error(f"Failed to update hosts file: {str(e)}")
            raise typer.Exit(1)
        return

    # Get root permission status from context
    has_root = ctx.obj.get("has_root", False) if ctx.obj else False

    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            # Determine which machine to spawn
            if wait_release and not machine_name:
                # Auto-detect unreleased machine
                print_debug("Auto-detecting unreleased machine...")
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description="Detecting upcoming machine release...", total=None
                    )
                    machine = machine_api.get_unreleased_machine()

                if not machine:
                    print_error("No upcoming machine release found")
                    print_info(
                        "Please specify a machine name or wait until a new machine is announced"
                    )
                    raise typer.Exit(1)

                print_debug(
                    f"Machine detected: id={machine.id}, name={machine.name}, release={getattr(machine, 'release', None)}"
                )
                print_success(f"Detected upcoming release: {machine.name}")
            elif machine_name:
                # Search for machine by name
                print_debug(f"Searching for machine by name: '{machine_name}'")
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Searching for machine '{machine_name}'...", total=None
                    )
                    machine = machine_api.search_machine(machine_name)
            else:
                # Neither wait_release nor machine_name provided
                print_error("Machine name is required unless using --release")
                print_info("Usage: htb-admin machine start <name>")
                print_info(
                    "   Or: htb-admin machine start --release  (auto-detects upcoming release)"
                )
                raise typer.Exit(1)

            if not machine:
                print_debug(f"Machine search returned no results for '{machine_name}'")
                print_error(f"Machine '{machine_name}' not found")
                raise typer.Exit(1)

            print_debug(
                f"Machine found: id={machine.id}, name={machine.name}, release={getattr(machine, 'release', None)}"
            )
            print_success(f"Found machine: {machine.name}")

            # Check if wait-release is needed
            if wait_release:
                from htb_admin.utils.scheduler import (
                    ReleaseScheduler,
                    get_release_time_from_api,
                    parse_release_time,
                )

                # Determine release time
                if release_time:
                    # Manual override provided
                    print_debug(f"Using manual release time override: '{release_time}'")
                    try:
                        target_time = parse_release_time(release_time)
                        print_debug(f"Parsed release time: {target_time.isoformat()}")
                        print_info(
                            f"Using manual release time: {target_time.strftime('%Y-%m-%d %H:%M:%S UTC')}"
                        )
                    except ValueError as e:
                        print_error(str(e))
                        raise typer.Exit(1)
                else:
                    # Try to get release time from API
                    print_debug("Extracting release time from machine object...")
                    target_time = get_release_time_from_api(machine)
                    if target_time:
                        print_debug(f"Release time resolved: {target_time.isoformat()}")
                        print_info(
                            f"Auto-detected release time: {target_time.strftime('%Y-%m-%d %H:%M:%S UTC')}"
                        )
                    else:
                        print_error(f"Could not auto-detect release time for '{machine.name}'")
                        print_info(
                            "Please provide release time manually with: --release-time 'YYYY-MM-DD HH:MM:SS'"
                        )
                        raise typer.Exit(1)

                # Pre-check VPN before countdown so we're ready to spawn instantly
                if not no_vpn_check and not _check_vpn_connected(machine.name):
                    raise typer.Exit(1)
                print_success("VPN verified, ready to spawn on release")

                # Schedule the spawn
                scheduler = ReleaseScheduler(target_time)
                success = scheduler.wait_for_release(machine.name, daemon=daemon)

                if not success:
                    # User cancelled
                    raise typer.Exit(0)

            if not wait_release:
                # Only check VPN here for non-release spawns (already done above for release)
                if not no_vpn_check and not _check_vpn_connected(machine.name):
                    raise typer.Exit(1)

            # Start machine (with retry logic if we just waited for release)
            # On release day HTB can be slow for several minutes, so retry aggressively.
            # Use a short initial delay on release spawns so we catch the API accepting
            # the request quickly (mirrors manually "spamming" the command).
            spawn_retry_attempts = 30 if wait_release else 1
            spawn_retry_delay = 1.0 if wait_release else 5.0
            spawn_retry_max_delay = 15.0
            last_spawn_error = None
            print_debug(
                f"Spawn config: attempts={spawn_retry_attempts}, retry_delay={spawn_retry_delay}s, max_delay={spawn_retry_max_delay}s, ensure_vpn_server={not wait_release}"
            )

            for spawn_attempt in range(spawn_retry_attempts):
                try:
                    with Progress(
                        SpinnerColumn(),
                        TextColumn("[progress.description]{task.description}"),
                        console=console,
                    ) as progress:
                        attempt_msg = f"Starting {machine.name}..."
                        if spawn_attempt > 0:
                            attempt_msg = f"Retrying spawn for {machine.name} (attempt {spawn_attempt + 1}/{spawn_retry_attempts})..."
                        progress.add_task(description=attempt_msg, total=None)
                        print_debug(
                            f"Spawn attempt {spawn_attempt + 1}/{spawn_retry_attempts} for machine_id={machine.id}"
                        )
                        # Skip VPN check if we already pre-checked before countdown
                        instance = machine_api.spawn_machine(
                            machine.id,
                            max_retries=max_retries,
                            retry_delay=retry_delay,
                            ensure_vpn_server=not wait_release,
                        )
                    # Success! Break out of retry loop
                    print_debug(
                        f"Spawn succeeded: ip={instance.ip}, machine_id={instance.machine_id}"
                    )
                    last_spawn_error = None
                    break
                except Exception as e:
                    last_spawn_error = e
                    print_debug(f"Spawn attempt {spawn_attempt + 1} failed: {e}")
                    if spawn_attempt < spawn_retry_attempts - 1:
                        # Exponential backoff capped at spawn_retry_max_delay
                        import time

                        delay = min(
                            spawn_retry_delay * (1.5 ** min(spawn_attempt, 5)),
                            spawn_retry_max_delay,
                        )
                        print_debug(f"Backoff delay: {delay:.1f}s before next attempt")
                        print_info(
                            f"Spawn attempt failed (machine may not be available yet), retrying in {delay:.0f}s..."
                        )
                        time.sleep(delay)
                    else:
                        # Out of retries
                        raise

            # If we had an error on the last attempt, raise it
            if last_spawn_error:
                raise last_spawn_error

            print_success("Machine started successfully!")
            console.print(f"IP: [yellow]{instance.ip}[/yellow]")

            # Build env vars for --run hook
            from htb_admin.utils.hooks import build_machine_env
            from htb_admin.utils.hooks import run_hook as execute_hook

            hook_env = build_machine_env(
                machine_name=machine.name,
                machine_ip=instance.ip or "",
                machine_os=str(getattr(machine, "os", "") or ""),
                machine_difficulty=str(getattr(machine, "difficulty", "") or ""),
            )

            # Update hosts file
            print_debug(
                f"Hosts update check: no_hosts={no_hosts}, auto_update={config.hosts.auto_update}, has_root={has_root}"
            )
            if not no_hosts and config.hosts.auto_update:
                if not has_root:
                    # Use run_elevated() so we return here after the hosts write
                    # (elevate_privileges() would sys.exit and the hook would never run)
                    print_info("Updating /etc/hosts (requires sudo)...")
                    rc = run_elevated(
                        ["--_post_start_ip", instance.ip, "--_post_start_name", machine.name]
                    )
                    if rc != 0:
                        print_warning("Failed to update hosts file with sudo")
                else:
                    try:
                        hosts_mgr = HostsManager()
                        hosts_mgr.add_entry(instance.ip, machine.name)
                        print_success(
                            f"Added to hosts file: {instance.ip} {machine.name.lower()}.htb"
                        )
                    except PermissionError:
                        print_warning("Failed to update hosts file (permission denied)")
                        print_info(
                            f"Run manually: sudo htb-admin machine hosts add {machine.name.lower()}"
                        )
                    except Exception as e:
                        print_error(f"Failed to update hosts file: {str(e)}")

            # Run hooks — always fire after hosts update attempt
            if config.hooks.enabled and config.hooks.post_spawn:
                execute_hook(
                    config.hooks.post_spawn,
                    env_vars=hook_env,
                    timeout=config.hooks.timeout,
                    hook_name="post_spawn hook",
                )
            if run_hook:
                execute_hook(
                    run_hook,
                    env_vars=hook_env,
                    timeout=config.hooks.timeout,
                    hook_name="--run",
                )

    except typer.Exit:
        raise
    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to start machine: {str(e)}")
        raise typer.Exit(1)


@app.command(name="list")
def list_machines(
    active: bool = typer.Option(None, "--active/--no-active", help="Include active machines"),
    retired: bool = typer.Option(False, "--retired", help="Include retired machines"),
    limit: int = typer.Option(
        None,
        "--limit",
        "-n",
        help="Maximum number of machines to show (default: 20 for retired, all for active)",
    ),
    os: str = typer.Option(None, "--os", help="Filter by operating system (Linux, Windows)"),
    difficulty: str = typer.Option(
        None, "--difficulty", "-d", help="Filter by difficulty (Easy, Medium, Hard, Insane)"
    ),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """List available machines."""
    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            # Determine which machines to fetch
            # If user specifies --retired, default to only retired (active=False)
            # If user specifies --active explicitly, use that value
            # Otherwise default to active machines
            if active is None:
                if retired:
                    # User only specified --retired, so show only retired
                    active = False
                else:
                    # Default: show active machines
                    active = True

            # Set default limit for retired machines
            if limit is None and retired and not active:
                # Default to 20 most recent retired machines
                limit = 20

            # Fetch machines based on filters
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                description = "Fetching machines"
                if retired and not active:
                    if limit:
                        description = f"Fetching {limit} most recent retired machines"
                    else:
                        description = "Fetching all retired machines"
                elif active and not retired:
                    description = "Fetching active machines"
                elif active and retired:
                    description = "Fetching all machines"

                progress.add_task(description=description, total=None)
                machines = machine_api.list_machines(active=active, retired=retired, limit=limit)

            if not machines:
                print_info("No machines found")
                return

            # Apply filters
            if os:
                machines = [m for m in machines if m.os and m.os.lower() == os.lower()]

            if difficulty:
                machines = [
                    m
                    for m in machines
                    if m.difficulty and str(m.difficulty).lower() == difficulty.lower()
                ]

            if not machines:
                print_info("No machines found matching filters")
                return

            if output == "json":
                print(json.dumps([m.model_dump() for m in machines], indent=2, default=str))
                return

            # Print the table
            print_machine_table(machines)

            # Print summary
            filter_parts = []
            if os:
                filter_parts.append(f"OS={os}")
            if difficulty:
                filter_parts.append(f"Difficulty={difficulty}")

            if filter_parts:
                print_info(f"Found {len(machines)} machine(s) ({', '.join(filter_parts)})")
            else:
                print_info(f"Found {len(machines)} machine(s)")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to list machines: {str(e)}")
        raise typer.Exit(1)


@app.command()
def stop(
    machine_name: str | None = typer.Argument(
        None, help="Machine name to stop (optional, stops active machine if not specified)"
    ),
) -> None:
    """Stop an active machine instance."""
    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            machine_ip = ""
            if machine_name:
                # Stop specific machine by name
                machine = machine_api.search_machine(machine_name)

                if not machine:
                    print_error(f"Machine '{machine_name}' not found")
                    raise typer.Exit(1)

                machine_id = machine.id
                display_name = machine.name
            else:
                # Stop currently active machine
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Checking for active machines...", total=None)
                    active_machines = machine_api.get_active_machines()

                if not active_machines:
                    print_info("No active machines to stop")
                    return

                instance = active_machines[0]
                machine_id = instance.machine_id
                display_name = instance.machine_name
                machine_ip = instance.ip or ""

            # Run pre_stop hook before terminating
            config = load_config()
            if config.hooks.enabled and config.hooks.pre_stop:
                from htb_admin.utils.hooks import build_machine_env
                from htb_admin.utils.hooks import run_hook as execute_hook

                execute_hook(
                    config.hooks.pre_stop,
                    env_vars=build_machine_env(display_name, machine_ip),
                    timeout=config.hooks.timeout,
                    hook_name="pre_stop hook",
                )

            # Stop machine
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description=f"Stopping {display_name}...", total=None)
                machine_api.stop_machine(machine_id)

            print_success(f"Machine '{display_name}' stopped successfully")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to stop machine: {str(e)}")
        raise typer.Exit(1)


@app.command()
def reset(
    machine_name: str | None = typer.Argument(
        None, help="Machine name to reset (optional, resets active machine if not specified)"
    ),
    update_hosts: bool = typer.Option(
        True, "--update-hosts/--no-update-hosts", help="Update hosts file if IP changes"
    ),
    max_retries: int = typer.Option(50, "--max-retries", help="Maximum retries to wait for new IP"),
    retry_delay: float = typer.Option(
        3.0, "--retry-delay", help="Delay between retries in seconds"
    ),
    _post_reset_ip: str | None = typer.Option(
        None, "--_post_reset_ip", hidden=True, help="Internal: IP from pre-elevation"
    ),
    _post_reset_name: str | None = typer.Option(
        None, "--_post_reset_name", hidden=True, help="Internal: machine name from pre-elevation"
    ),
) -> None:
    """Reset a machine instance and update hosts file if IP changes."""
    import time

    from htb_admin.utils.permissions import has_root_permissions, run_elevated

    # Handle post-reset elevation mode (when called with sudo after getting new IP)
    if _post_reset_ip and _post_reset_name:
        if not has_root_permissions():
            print_error("Internal error: post-reset mode requires root")
            raise typer.Exit(1)

        try:
            hosts_mgr = HostsManager()
            hosts_mgr.add_entry(_post_reset_ip, _post_reset_name)
            print_success(f"Updated hosts file: {_post_reset_ip} {_post_reset_name.lower()}.htb")
        except Exception as e:
            print_error(f"Failed to update hosts file: {str(e)}")
            raise typer.Exit(1)
        return

    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            if machine_name:
                # Reset specific machine by name
                machine = machine_api.search_machine(machine_name)

                if not machine:
                    print_error(f"Machine '{machine_name}' not found")
                    raise typer.Exit(1)

                machine_id = machine.id
                display_name = machine.name
            else:
                # Reset currently active machine
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Checking for active machines...", total=None)
                    active_machines = machine_api.get_active_machines()

                if not active_machines:
                    print_info("No active machines to reset")
                    return

                instance = active_machines[0]
                machine_id = instance.machine_id
                display_name = instance.machine_name

            # Get current IP and VPN server before reset (for comparison)
            old_ip = None
            machine_vpn_server_id = None
            active_machines = machine_api.get_active_machines()
            for inst in active_machines:
                if inst.machine_id == machine_id:
                    old_ip = inst.ip
                    machine_vpn_server_id = inst.vpn_server_id
                    break

            # Check for VPN mismatch and warn user
            _check_vpn_mismatch(machine_vpn_server_id, display_name, client)

            # Reset machine
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description=f"Resetting {display_name}...", total=None)
                machine_api.reset_machine(machine_id)

            print_success(f"Machine '{display_name}' reset successfully")

            # Wait for new IP address (or confirm machine is back up)
            new_ip = None
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description="Waiting for machine to come back up...", total=None)

                for attempt in range(max_retries):
                    active_machines = machine_api.get_active_machines()

                    for inst in active_machines:
                        if inst.machine_id == machine_id and inst.ip:
                            new_ip = inst.ip
                            break

                    # If we found an IP (even if same), break
                    if new_ip:
                        break

                    # Wait before next retry
                    if attempt < max_retries - 1:
                        time.sleep(retry_delay)

            if new_ip:
                print_info(f"New IP address: {new_ip}")

                # Check if IP changed and update hosts if needed
                if old_ip and new_ip != old_ip and update_hosts:
                    print_info(f"IP address changed: {old_ip} -> {new_ip}")

                    # Check if machine is in hosts file
                    hosts_mgr = HostsManager()
                    if hosts_mgr.has_entry(display_name):
                        print_info("Updating hosts file...")

                        # Update hosts file (this will need elevation if not root)
                        if not has_root_permissions():
                            print_info("Updating /etc/hosts (requires sudo)...")
                            rc = run_elevated(
                                ["--_post_reset_ip", new_ip, "--_post_reset_name", display_name]
                            )
                            if rc != 0:
                                print_warning("Failed to update hosts file with sudo")
                        else:
                            # We have root, update the hosts file
                            hosts_mgr.add_entry(new_ip, display_name)
                            print_success(
                                f"Updated hosts file: {new_ip} {display_name.lower()}.htb"
                            )
                    else:
                        print_info(f"{display_name.lower()}.htb not in hosts file, skipping update")
                        print_info(
                            f"Run 'htb-admin machine hosts add {display_name.lower()}' to add it"
                        )
                elif not old_ip or new_ip == old_ip:
                    print_info("IP address unchanged")
            else:
                print_warning("Could not retrieve new IP address after reset")
                print_info(
                    "The machine may still be resetting. Check with 'htb-admin machine list --active'"
                )

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to reset machine: {str(e)}")
        raise typer.Exit(1)


@app.command()
def info(
    machine_name: str | None = typer.Argument(
        None, help="Machine name (optional, shows active machine if not specified)"
    ),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """Display detailed machine information."""
    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            if machine_name:
                # Get info for specific machine
                machine = machine_api.search_machine(machine_name)

                if not machine:
                    print_error(f"Machine '{machine_name}' not found")
                    raise typer.Exit(1)

                machine_id = machine.id
            else:
                # Get info for currently active machine
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Checking for active machines...", total=None)
                    active_machines = machine_api.get_active_machines()

                if not active_machines:
                    print_info("No active machines. Specify a machine name to view info.")
                    return

                machine_id = active_machines[0].machine_id

            # Get detailed info (including bloods)
            machine = machine_api.get_machine_detailed(machine_id)

            # Get recent activity
            recent_activity = machine_api.get_machine_activity(machine_id)

            if output == "json":
                data = machine.model_dump()
                data["recent_activity"] = [a.model_dump() for a in (recent_activity or [])]
                print(json.dumps(data, indent=2, default=str))
                return

            # Import the detailed formatter
            from htb_admin.utils.formatters import print_machine_detailed

            print_machine_detailed(machine, recent_activity=recent_activity)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get machine info: {str(e)}")
        raise typer.Exit(1)


@app.command()
def submit(
    flag: str = typer.Argument(..., help="Flag to submit"),
    machine_name: str | None = typer.Argument(
        None, help="Machine name (optional, auto-detects active machine if not specified)"
    ),
    difficulty: int | None = typer.Option(None, "--difficulty", help="Rate difficulty (1-10)"),
) -> None:
    """Submit a flag for a machine."""
    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            machine_ip = ""
            if machine_name:
                # Submit for specific machine by name
                machine = machine_api.search_machine(machine_name)

                if not machine:
                    print_error(f"Machine '{machine_name}' not found")
                    raise typer.Exit(1)

                machine_id = machine.id
                display_name = machine.name
            else:
                # Submit for currently active machine
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Checking for active machines...", total=None)
                    active_machines = machine_api.get_active_machines()

                if not active_machines:
                    print_info("No active machines. Specify a machine name to submit for.")
                    return

                instance = active_machines[0]
                machine_id = instance.machine_id
                display_name = instance.machine_name
                machine_ip = instance.ip or ""

            # Submit flag
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description="Submitting flag...", total=None)
                success = machine_api.submit_flag(machine_id, flag, difficulty)

            if success:
                print_success(f"Flag accepted for '{display_name}'!")
                # Run post_submit hook
                config = load_config()
                if config.hooks.enabled and config.hooks.post_submit:
                    from htb_admin.utils.hooks import build_machine_env
                    from htb_admin.utils.hooks import run_hook as execute_hook

                    hook_env = build_machine_env(display_name, machine_ip)
                    hook_env["HTB_FLAG"] = flag
                    execute_hook(
                        config.hooks.post_submit,
                        env_vars=hook_env,
                        timeout=config.hooks.timeout,
                        hook_name="post_submit hook",
                    )
            else:
                print_error("Incorrect flag")
                raise typer.Exit(1)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to submit flag: {str(e)}")
        raise typer.Exit(1)


# Hosts commands
@hosts_app.command(name="add")
def hosts_add(
    machine_name: str = typer.Argument(..., help="Machine name"),
    ip: str | None = typer.Option(
        None, "--ip", help="IP address (fetched from API if not provided)"
    ),
) -> None:
    """Add machine to hosts file."""
    from htb_admin.utils.permissions import elevate_privileges, has_root_permissions

    # If IP is not provided and we're not root yet, fetch it first (requires API access)
    if ip is None and not has_root_permissions():
        try:
            with HTBClient() as client:
                machine_api = MachineAPI(client)

                # Get active instances
                instances = machine_api.get_active_machines()

                # Find instance
                instance = None
                for inst in instances:
                    if inst.machine_name.lower() == machine_name.lower():
                        instance = inst
                        break

                if not instance:
                    print_error(f"No active instance found for '{machine_name}'")
                    print_info(f"Start the machine first: htb-admin machine start {machine_name}")
                    raise typer.Exit(1)

                ip = instance.ip

                if not ip:
                    print_error(
                        f"Machine '{machine_name}' is active but has no IP yet — try again in a moment"
                    )
                    raise typer.Exit(1)

        except Exception as e:
            print_error(f"Failed to fetch machine info: {str(e)}")
            raise typer.Exit(1)

    # Now check if we need elevated privileges for writing to hosts file
    if not has_root_permissions():
        print_info("Elevated privileges required. Re-launching with sudo...")
        # Re-execute with the IP address passed as argument
        import sys

        sys.argv.extend(["--ip", ip])
        elevate_privileges()
        # elevate_privileges() will exit this process and run the elevated one
        # We only reach here if elevation failed
        return

    # At this point we have root privileges and IP address
    # If we still don't have IP, fetch it (this shouldn't happen normally)
    if ip is None:
        try:
            with HTBClient() as client:
                machine_api = MachineAPI(client)
                instances = machine_api.get_active_machines()
                instance = None
                for inst in instances:
                    if inst.machine_name.lower() == machine_name.lower():
                        instance = inst
                        break
                if not instance:
                    print_error(f"No active instance found for '{machine_name}'")
                    raise typer.Exit(1)
                ip = instance.ip
        except Exception as e:
            print_error(f"Failed to fetch machine info: {str(e)}")
            raise typer.Exit(1)

    try:
        # Add to hosts
        hosts_mgr = HostsManager()
        hosts_mgr.add_entry(ip, machine_name)
        print_success(f"Added to hosts file: {ip} {machine_name.lower()}.htb")

    except PermissionError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to add hosts entry: {str(e)}")
        raise typer.Exit(1)


@hosts_app.command(name="remove")
def hosts_remove(
    machine_name: str = typer.Argument(..., help="Machine name"),
    config_cleaned: bool = typer.Option(False, "--config-cleaned", hidden=True),
) -> None:
    """Remove machine from hosts file (including all vhosts)."""
    from htb_admin.utils.permissions import elevate_privileges, has_root_permissions

    machine_name_lower = machine_name.lower()

    # Clean up vhosts from config first (before elevation, uses user's home dir)
    if not has_root_permissions():
        from htb_admin.config import load_config, save_config

        config = load_config()
        if machine_name_lower in config.vhosts:
            del config.vhosts[machine_name_lower]
            save_config(config)
            config_cleaned = True

        # Pass config_cleaned flag to elevated process
        print_info("Elevated privileges required. Re-launching with sudo...")
        if config_cleaned:
            import sys

            sys.argv.extend(["--config-cleaned"])
        elevate_privileges()
        # elevate_privileges() will exit this process and run the elevated one
        # We only reach here if elevation failed
        return

    try:
        hosts_mgr = HostsManager()
        hosts_removed = hosts_mgr.remove_all_for_machine(machine_name)

        if hosts_removed:
            print_success(
                f"Removed from hosts file: {machine_name_lower}.htb (including all vhosts)"
            )
        elif config_cleaned:
            print_success(f"Cleaned up vhost config for {machine_name_lower}")
        else:
            print_info(f"No entry found for {machine_name_lower}.htb")

    except PermissionError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to remove hosts entry: {str(e)}")
        raise typer.Exit(1)


@hosts_app.command(name="list")
def hosts_list() -> None:
    """List all HTB hosts entries."""
    try:
        hosts_mgr = HostsManager()
        entries = hosts_mgr.list_htb_entries()

        if not entries:
            print_info("No HTB entries found in hosts file")
            return

        from htb_admin.utils.formatters import print_hosts_table

        print_hosts_table(entries)

    except Exception as e:
        print_error(f"Failed to list hosts entries: {str(e)}")
        raise typer.Exit(1)


# Vhost commands
@vhost_app.command(name="add")
def vhost_add(
    machine_name: str = typer.Argument(..., help="Machine name"),
    vhost: str = typer.Argument(
        ..., help="Virtual host subdomain (e.g., 'dc' for dc.lame.htb) or full domain"
    ),
    ip: str | None = typer.Option(
        None, "--ip", help="IP address (fetched from API if not provided)"
    ),
) -> None:
    """Add virtual host for a machine.

    Examples:
        htb-admin machine vhost add lame dc          # Adds dc.lame.htb
        htb-admin machine vhost add lame admin       # Adds admin.lame.htb
        htb-admin machine vhost add lame dc.lame.htb # Adds dc.lame.htb (full domain)
    """
    from htb_admin.utils.permissions import elevate_privileges, has_root_permissions

    # Construct full domain from vhost and machine name
    # If vhost already contains the machine name or .htb, use it as-is
    # Otherwise, construct subdomain.machinename.htb
    machine_name_lower = machine_name.lower()

    if ".htb" in vhost or f".{machine_name_lower}." in vhost:
        # User provided full domain
        full_domain = vhost.lower()
    else:
        # User provided subdomain, construct full domain
        full_domain = f"{vhost.lower()}.{machine_name_lower}.htb"

    # If IP is not provided and we're not root yet, fetch it first (requires API access)
    if ip is None and not has_root_permissions():
        try:
            with HTBClient() as client:
                machine_api = MachineAPI(client)

                # Get active instances
                instances = machine_api.get_active_machines()

                # Find instance
                instance = None
                for inst in instances:
                    if inst.machine_name.lower() == machine_name_lower:
                        instance = inst
                        break

                if not instance:
                    print_error(f"No active instance found for '{machine_name}'")
                    raise typer.Exit(1)

                ip = instance.ip

                if not ip:
                    print_error(
                        f"Machine '{machine_name}' is active but has no IP yet — try again in a moment"
                    )
                    raise typer.Exit(1)

        except Exception as e:
            print_error(f"Failed to fetch machine info: {str(e)}")
            raise typer.Exit(1)

    # Now check if we need elevated privileges for writing to hosts file
    if not has_root_permissions():
        print_info("Elevated privileges required. Re-launching with sudo...")
        # Re-execute with the IP address passed as argument
        import sys

        sys.argv.extend(["--ip", ip])
        elevate_privileges()
        # elevate_privileges() will exit this process and run the elevated one
        # We only reach here if elevation failed
        return

    # At this point we have root privileges and IP address
    # If we still don't have IP, fetch it (this shouldn't happen normally)
    if ip is None:
        try:
            with HTBClient() as client:
                machine_api = MachineAPI(client)
                instances = machine_api.get_active_machines()
                instance = None
                for inst in instances:
                    if inst.machine_name.lower() == machine_name_lower:
                        instance = inst
                        break
                if not instance:
                    print_error(f"No active instance found for '{machine_name}'")
                    raise typer.Exit(1)
                ip = instance.ip
        except Exception as e:
            print_error(f"Failed to fetch machine info: {str(e)}")
            raise typer.Exit(1)

    try:
        # Add vhost
        hosts_mgr = HostsManager()
        hosts_mgr.add_entry(ip, full_domain)
        print_success(f"Added vhost: {ip} {full_domain}")

        # Save to config
        from htb_admin.config import load_config, save_config

        config = load_config()
        if machine_name_lower not in config.vhosts:
            config.vhosts[machine_name_lower] = []
        if full_domain not in config.vhosts[machine_name_lower]:
            config.vhosts[machine_name_lower].append(full_domain)
        save_config(config)

    except PermissionError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to add vhost: {str(e)}")
        raise typer.Exit(1)


@vhost_app.command(name="remove")
def vhost_remove(
    machine_name: str = typer.Argument(..., help="Machine name"),
    vhost: str = typer.Argument(..., help="Virtual host subdomain (e.g., 'dc') or full domain"),
    config_cleaned: bool = typer.Option(False, "--config-cleaned", hidden=True),
) -> None:
    """Remove virtual host for a machine.

    Examples:
        htb-admin machine vhost remove lame dc          # Removes dc.lame.htb
        htb-admin machine vhost remove lame dc.lame.htb # Removes dc.lame.htb (full domain)
    """
    from htb_admin.utils.permissions import elevate_privileges, has_root_permissions

    # Construct full domain from vhost and machine name
    machine_name_lower = machine_name.lower()

    if ".htb" in vhost or f".{machine_name_lower}." in vhost:
        # User provided full domain
        full_domain = vhost.lower()
    else:
        # User provided subdomain, construct full domain
        full_domain = f"{vhost.lower()}.{machine_name_lower}.htb"

    # Clean up config first (before elevation, uses user's home dir)
    if not has_root_permissions():
        from htb_admin.config import load_config, save_config

        config = load_config()
        if machine_name_lower in config.vhosts and full_domain in config.vhosts[machine_name_lower]:
            config.vhosts[machine_name_lower].remove(full_domain)
            if not config.vhosts[machine_name_lower]:
                del config.vhosts[machine_name_lower]
            save_config(config)
            config_cleaned = True

        # Pass config_cleaned flag to elevated process
        print_info("Elevated privileges required. Re-launching with sudo...")
        if config_cleaned:
            import sys

            sys.argv.extend(["--config-cleaned"])
        elevate_privileges()
        # elevate_privileges() will exit this process and run the elevated one
        # We only reach here if elevation failed
        return

    try:
        hosts_mgr = HostsManager()
        hosts_removed = hosts_mgr.remove_entry(full_domain)

        if hosts_removed:
            print_success(f"Removed vhost: {full_domain}")
        elif config_cleaned:
            print_success(f"Cleaned up vhost config: {full_domain}")
        else:
            print_info(f"No entry found for {full_domain}")

    except PermissionError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to remove vhost: {str(e)}")
        raise typer.Exit(1)


@vhost_app.command(name="list")
def vhost_list(
    machine_name: str | None = typer.Argument(None, help="Machine name (optional)"),
) -> None:
    """List virtual hosts."""
    from htb_admin.config import load_config

    config = load_config()

    if machine_name:
        # List vhosts for specific machine
        if machine_name in config.vhosts:
            console.print(f"\n[bold]Virtual hosts for {machine_name}:[/bold]\n")
            for vhost in config.vhosts[machine_name]:
                console.print(f"  • {vhost}")
            console.print()
        else:
            print_info(f"No vhosts configured for {machine_name}")
    else:
        # List all vhosts
        if config.vhosts:
            console.print("\n[bold]All virtual hosts:[/bold]\n")
            for machine, vhosts in config.vhosts.items():
                console.print(f"[cyan]{machine}:[/cyan]")
                for vhost in vhosts:
                    console.print(f"  • {vhost}")
                console.print()
        else:
            print_info("No vhosts configured")
