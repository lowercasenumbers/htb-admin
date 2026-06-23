"""Challenge management commands."""

import json
import os
import time
import zipfile
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.challenges import ChallengeAPI
from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.utils.formatters import print_error, print_info, print_success, print_warning

console = Console()

app = typer.Typer(
    help="Challenge management commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command(name="list")
def list_challenges(
    category: str | None = typer.Option(None, "--category", "-c", help="Filter by category"),
    retired: bool = typer.Option(False, "--retired", "-r", help="Include retired challenges"),
    limit: int | None = typer.Option(None, "--limit", "-l", help="Maximum number to show"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """List available challenges."""
    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Fetching challenges...", total=None)
                challenges = challenge_api.list_challenges(
                    retired=retired,
                    category=category,
                    limit=limit,
                )

            if not challenges:
                print_warning("No challenges found")
                return

            if output == "json":
                print(json.dumps([c.model_dump() for c in challenges], indent=2, default=str))
                return

            # Import here to avoid circular imports
            from htb_admin.utils.formatters import print_challenge_table

            print_challenge_table(challenges)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to list challenges: {e}")
        raise typer.Exit(1)


@app.command(name="info")
def info(
    challenge_name: str = typer.Argument(..., help="Challenge name"),
    debug: bool = typer.Option(False, "--debug", help="Show raw API response"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """Show challenge details."""
    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Fetching challenge info...", total=None)

                # Try by ID first if numeric
                challenge = None
                if challenge_name.isdigit():
                    try:
                        challenge = challenge_api.get_challenge(int(challenge_name))
                    except Exception:
                        pass

                if not challenge:
                    challenge = challenge_api.search_challenge(challenge_name)

            if not challenge:
                print_error(f"Challenge not found: {challenge_name}")
                raise typer.Exit(1)

            if debug:
                raw_data = client.get(f"/challenge/info/{challenge.id}")
                console.print(raw_data)
                return

            if output == "json":
                print(json.dumps(challenge.model_dump(), indent=2, default=str))
                return

            # Import here to avoid circular imports
            from htb_admin.utils.formatters import print_challenge_info

            print_challenge_info(challenge)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to get challenge info: {e}")
        raise typer.Exit(1)


@app.command(name="download")
def download(
    challenge_name: str = typer.Argument(..., help="Challenge name"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output directory"),
    unzip: bool = typer.Option(False, "--unzip", "-u", help="Extract files after download"),
) -> None:
    """Download challenge files."""
    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            # Find challenge
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Finding challenge...", total=None)

                challenge = None
                if challenge_name.isdigit():
                    try:
                        challenge = challenge_api.get_challenge(int(challenge_name))
                    except Exception:
                        pass

                if not challenge:
                    challenge = challenge_api.search_challenge(challenge_name)

            if not challenge:
                print_error(f"Challenge not found: {challenge_name}")
                raise typer.Exit(1)

            if not challenge.has_download:
                print_warning(f"Challenge '{challenge.name}' has no downloadable files")
                raise typer.Exit(1)

            # Download
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description=f"Downloading {challenge.name}...", total=None)
                output_path = challenge_api.download_challenge(challenge.id, output)

            print_success(f"Downloaded to: {output_path}")

            # Extract if requested
            if unzip:
                extract_dir = output_path.parent
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task(description="Extracting files...", total=None)
                    with zipfile.ZipFile(output_path, "r") as zf:
                        dest = extract_dir.resolve()
                        for member in zf.infolist():
                            target = (dest / member.filename).resolve()
                            if not str(target).startswith(str(dest) + os.sep) and target != dest:
                                raise RuntimeError(f"Unsafe path in archive: {member.filename}")
                        zf.extractall(dest, pwd=b"hackthebox")

                # Remove ZIP after extraction
                output_path.unlink()
                print_success(f"Extracted to: {extract_dir}")
            else:
                print_info("ZIP Password: hackthebox")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to download challenge: {e}")
        raise typer.Exit(1)


@app.command(name="start")
def start(
    challenge_name: str | None = typer.Argument(
        None, help="Challenge name (optional if --release)"
    ),
    wait_release: bool = typer.Option(
        False,
        "--release",
        "--wait-release",
        help="Target the upcoming release: auto-detect the unreleased challenge and wait for its release time",
    ),
    release_time: str | None = typer.Option(
        None, "--release-time", help="Manual release time override"
    ),
    daemon: bool = typer.Option(False, "--daemon", "-d", help="Run in background mode"),
) -> None:
    """Start a challenge Docker instance."""
    import sys

    if "--wait-release" in sys.argv:
        print_warning(
            "--wait-release is deprecated; use --release instead. The old flag will be removed in a future release."
        )

    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            # Determine which challenge to start
            if wait_release and not challenge_name:
                # Auto-detect unreleased challenge
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task(description="Finding unreleased challenge...", total=None)
                    challenge = challenge_api.get_unreleased_challenge()

                if not challenge:
                    print_error("No unreleased challenge found")
                    raise typer.Exit(1)

            elif challenge_name:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task(description="Finding challenge...", total=None)

                    challenge = None
                    if challenge_name.isdigit():
                        try:
                            challenge = challenge_api.get_challenge(int(challenge_name))
                        except Exception:
                            pass

                    if not challenge:
                        challenge = challenge_api.search_challenge(challenge_name)

                if not challenge:
                    print_error(f"Challenge not found: {challenge_name}")
                    raise typer.Exit(1)

            else:
                print_error("Challenge name is required unless using --release")
                print_info("Usage: htb-admin challenge start <name>")
                print_info("   Or: htb-admin challenge start --release")
                raise typer.Exit(1)

            print_success(f"Found challenge: {challenge.name}")

            if not challenge.has_docker:
                print_warning(f"Challenge '{challenge.name}' does not have a Docker instance")
                raise typer.Exit(1)

            # Handle wait-release
            if wait_release:
                from htb_admin.utils.scheduler import (
                    ReleaseScheduler,
                    get_release_time_from_api,
                    parse_release_time,
                )

                # Determine release time
                if release_time:
                    target_time = parse_release_time(release_time)
                    if not target_time:
                        print_error(f"Invalid release time format: {release_time}")
                        raise typer.Exit(1)
                else:
                    target_time = get_release_time_from_api(challenge)
                    if not target_time:
                        print_warning("Could not determine release time, starting immediately...")
                    else:
                        print_info(f"Release time: {target_time}")

                if target_time:
                    scheduler = ReleaseScheduler(target_time)
                    success = scheduler.wait_for_release(challenge.name, daemon=daemon)

                    if not success:
                        print_error("Wait cancelled")
                        raise typer.Exit(1)

            # Start instance with retry logic
            start_retry_attempts = 3 if wait_release else 1
            start_retry_delay = 2.0
            last_error = None

            for attempt in range(start_retry_attempts):
                try:
                    with Progress(
                        SpinnerColumn(),
                        TextColumn("[progress.description]{task.description}"),
                        console=console,
                        transient=True,
                    ) as progress:
                        if attempt > 0:
                            msg = f"Retrying start ({attempt + 1}/{start_retry_attempts})..."
                        else:
                            msg = f"Starting {challenge.name}..."
                        progress.add_task(description=msg, total=None)
                        instance = challenge_api.start_instance(challenge.id)

                    last_error = None
                    break
                except Exception as e:
                    last_error = e
                    if attempt < start_retry_attempts - 1:
                        print_info(f"Start failed, retrying in {start_retry_delay}s...")
                        time.sleep(start_retry_delay)

            if last_error:
                raise last_error

            print_success("Challenge instance started!")
            if instance.connection_string:
                console.print(f"  [cyan]Connect to:[/cyan] {instance.connection_string}")
            elif instance.ip:
                console.print(f"  [cyan]IP:[/cyan] {instance.ip}")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to start challenge: {e}")
        raise typer.Exit(1)


@app.command(name="stop")
def stop(
    challenge_name: str = typer.Argument(..., help="Challenge name"),
) -> None:
    """Stop a challenge Docker instance."""
    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            # Find challenge
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Finding challenge...", total=None)

                challenge = None
                if challenge_name.isdigit():
                    try:
                        challenge = challenge_api.get_challenge(int(challenge_name))
                    except Exception:
                        pass

                if not challenge:
                    challenge = challenge_api.search_challenge(challenge_name)

            if not challenge:
                print_error(f"Challenge not found: {challenge_name}")
                raise typer.Exit(1)

            # Stop instance
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description=f"Stopping {challenge.name}...", total=None)
                challenge_api.stop_instance(challenge.id)

            print_success(f"Challenge instance stopped: {challenge.name}")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to stop challenge: {e}")
        raise typer.Exit(1)


@app.command(name="submit")
def submit(
    challenge_name: str = typer.Argument(..., help="Challenge name"),
    flag: str = typer.Argument(..., help="Flag to submit"),
    difficulty: int | None = typer.Option(
        None, "--difficulty", "-d", help="Difficulty rating (10-100, optional)"
    ),
) -> None:
    """Submit a flag for a challenge."""
    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            # Find challenge
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Finding challenge...", total=None)

                challenge = None
                if challenge_name.isdigit():
                    try:
                        challenge = challenge_api.get_challenge(int(challenge_name))
                    except Exception:
                        pass

                if not challenge:
                    challenge = challenge_api.search_challenge(challenge_name)

            if not challenge:
                print_error(f"Challenge not found: {challenge_name}")
                raise typer.Exit(1)

            # Validate difficulty only when explicitly provided
            if difficulty is not None and (
                difficulty < 10 or difficulty > 100 or difficulty % 10 != 0
            ):
                print_error(
                    "Difficulty must be a multiple of 10 between 10 and 100 (e.g. 10, 20, ... 100)"
                )
                raise typer.Exit(1)

            # Submit flag
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Submitting flag...", total=None)
                success, message = challenge_api.submit_flag(challenge.id, flag, difficulty)

            if success:
                print_success(f"Correct! {message}")
            else:
                print_error(f"Incorrect: {message}")
                raise typer.Exit(1)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to submit flag: {e}")
        raise typer.Exit(1)


@app.command(name="categories")
def categories() -> None:
    """List challenge categories."""
    try:
        with HTBClient() as client:
            challenge_api = ChallengeAPI(client)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Fetching categories...", total=None)
                cats = challenge_api.get_categories()

            if not cats:
                print_warning("No categories found")
                return

            from rich.table import Table

            table = Table(title="Challenge Categories")
            table.add_column("Name", style="cyan")
            table.add_column("Challenges", style="green", justify="right")

            for cat in cats:
                table.add_row(cat.name, str(cat.challenges_count))

            console.print(table)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to list categories: {e}")
        raise typer.Exit(1)
