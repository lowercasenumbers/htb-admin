"""Sherlock management commands."""

import json
import os
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.api.sherlocks import SherlockAPI
from htb_admin.utils.formatters import print_error, print_info, print_success, print_warning

console = Console()

app = typer.Typer(
    help="Sherlock management commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command(name="list")
def list_sherlocks(
    category: str | None = typer.Option(None, "--category", "-c", help="Filter by category"),
    retired: bool = typer.Option(False, "--retired", "-r", help="Show retired sherlocks"),
    active: bool = typer.Option(False, "--active", "-a", help="Show active sherlocks (default)"),
    unreleased: bool = typer.Option(
        False, "--unreleased", "-u", help="Show only unreleased sherlocks"
    ),
    limit: int | None = typer.Option(None, "--limit", "-l", help="Maximum number to show"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """List available sherlocks."""
    try:
        with HTBClient() as client:
            sherlock_api = SherlockAPI(client)

            # Default to active if neither flag is set
            show_retired = retired and not active

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                if unreleased:
                    progress.add_task(description="Finding unreleased sherlocks...", total=None)
                    found = sherlock_api.get_unreleased_sherlock()
                    sherlocks = [found] if found else []
                else:
                    progress.add_task(description="Fetching sherlocks...", total=None)
                    sherlocks = sherlock_api.list_sherlocks(
                        retired=show_retired,
                        category=category,
                        limit=limit,
                    )

            if not sherlocks:
                print_warning("No sherlocks found")
                return

            if output == "json":
                print(json.dumps([s.model_dump() for s in sherlocks], indent=2, default=str))
                return

            from htb_admin.utils.formatters import print_sherlock_table

            print_sherlock_table(sherlocks)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to list sherlocks: {e}")
        raise typer.Exit(1)


@app.command(name="info")
def info(
    sherlock_name: str = typer.Argument(..., help="Sherlock name"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """Show sherlock details and tasks."""
    try:
        with HTBClient() as client:
            sherlock_api = SherlockAPI(client)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Fetching sherlock info...", total=None)

                # Try by ID first if numeric
                sherlock = None
                if sherlock_name.isdigit():
                    try:
                        sherlock = sherlock_api.get_sherlock(int(sherlock_name))
                    except Exception:
                        pass

                if not sherlock:
                    sherlock = sherlock_api.search_sherlock(sherlock_name)

            if not sherlock:
                print_error(f"Sherlock not found: {sherlock_name}")
                raise typer.Exit(1)

            # Fetch tasks
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Fetching tasks...", total=None)
                tasks = sherlock_api.get_tasks(sherlock.id)

            if output == "json":
                data = sherlock.model_dump()
                data["tasks"] = [t.model_dump() for t in tasks]
                print(json.dumps(data, indent=2, default=str))
                return

            from htb_admin.utils.formatters import print_sherlock_info

            print_sherlock_info(sherlock, tasks)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to get sherlock info: {e}")
        raise typer.Exit(1)


@app.command(name="download")
def download(
    sherlock_name: str | None = typer.Argument(None, help="Sherlock name (optional if --release)"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output directory"),
    unzip: bool = typer.Option(False, "--unzip", "-u", help="Extract files after download"),
    wait_release: bool = typer.Option(
        False,
        "--release",
        "--wait-release",
        help="Target the upcoming release: auto-detect the unreleased sherlock and wait for its release time",
    ),
    release_time: str | None = typer.Option(
        None, "--release-time", help="Manual release time override"
    ),
    daemon: bool = typer.Option(False, "--daemon", "-d", help="Run in background mode"),
) -> None:
    """Download sherlock evidence files."""
    import sys

    if "--wait-release" in sys.argv:
        print_warning(
            "--wait-release is deprecated; use --release instead. The old flag will be removed in a future release."
        )

    try:
        with HTBClient() as client:
            sherlock_api = SherlockAPI(client)

            if not sherlock_name and not wait_release:
                print_error("Sherlock name is required unless using --release")
                print_info("Usage: htb-admin sherlock download <name>")
                print_info("   Or: htb-admin sherlock download --release")
                raise typer.Exit(1)

            # Find sherlock
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                if wait_release and not sherlock_name:
                    progress.add_task(description="Finding unreleased sherlock...", total=None)
                    sherlock = sherlock_api.get_unreleased_sherlock()
                else:
                    progress.add_task(description="Finding sherlock...", total=None)
                    sherlock = None
                    if sherlock_name and sherlock_name.isdigit():
                        try:
                            sherlock = sherlock_api.get_sherlock(int(sherlock_name))
                        except Exception:
                            pass

                    if not sherlock and sherlock_name:
                        sherlock = sherlock_api.search_sherlock(sherlock_name)

            if not sherlock:
                if wait_release and not sherlock_name:
                    print_error("No unreleased sherlock found")
                else:
                    print_error(f"Sherlock not found: {sherlock_name}")
                raise typer.Exit(1)

            print_success(f"Found sherlock: {sherlock.name}")

            # Handle wait-release
            if wait_release:
                from htb_admin.utils.scheduler import (
                    ReleaseScheduler,
                    get_release_time_from_api,
                    parse_release_time,
                )

                if release_time:
                    target_time = parse_release_time(release_time)
                else:
                    target_time = get_release_time_from_api(sherlock)
                    if not target_time:
                        print_warning(
                            "Could not determine release time, downloading immediately..."
                        )
                    else:
                        print_info(f"Release time: {target_time}")

                if target_time:
                    scheduler = ReleaseScheduler(target_time)
                    success = scheduler.wait_for_release(sherlock.name, daemon=daemon)

                    if not success:
                        print_error("Wait cancelled")
                        raise typer.Exit(1)

            # Download
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description=f"Downloading {sherlock.name}...", total=None)
                output_path = sherlock_api.download_sherlock(sherlock.id, output)

            print_success(f"Downloaded to: {output_path}")

            # Auto-unzip when using --wait-release, or when --unzip is set
            should_unzip = unzip or wait_release
            if should_unzip:
                extract_dir = output_path.parent
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task(description="Extracting files...", total=None)
                    _extract_zip(output_path, extract_dir)

                # Remove ZIP after extraction
                output_path.unlink()
                print_success(f"Extracted to: {extract_dir}")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to set up.")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to download sherlock: {e}")
        raise typer.Exit(1)


@app.command(name="submit")
def submit(
    sherlock_name: str = typer.Argument(..., help="Sherlock name"),
    task_id: int = typer.Argument(..., help="Task ID to submit answer for"),
    flag: str = typer.Argument(..., help="Answer to submit"),
) -> None:
    """Submit an answer for a sherlock task."""
    try:
        with HTBClient() as client:
            sherlock_api = SherlockAPI(client)

            # Find sherlock
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Finding sherlock...", total=None)

                sherlock = None
                if sherlock_name.isdigit():
                    try:
                        sherlock = sherlock_api.get_sherlock(int(sherlock_name))
                    except Exception:
                        pass

                if not sherlock:
                    sherlock = sherlock_api.search_sherlock(sherlock_name)

            if not sherlock:
                print_error(f"Sherlock not found: {sherlock_name}")
                raise typer.Exit(1)

            # Submit answer
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task(description="Submitting answer...", total=None)
                success, message = sherlock_api.submit_task(sherlock.id, task_id, flag)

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
        print_error(f"Failed to submit answer: {e}")
        raise typer.Exit(1)


def _extract_zip(zip_path: Path, extract_dir: Path) -> None:
    """
    Extract a ZIP file, trying Python zipfile first then falling back to 7z.

    Sherlock evidence ZIPs may use compression methods (e.g. deflate64)
    that Python's zipfile doesn't support. Falls back to 7z which handles
    all common formats.

    Args:
        zip_path: Path to ZIP file
        extract_dir: Directory to extract into
    """
    import subprocess
    import zipfile

    # Try Python zipfile first
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            # Check if any files use unsupported compression (type 99 = AES)
            for info in zf.infolist():
                if info.compress_type not in (
                    zipfile.ZIP_STORED,
                    zipfile.ZIP_DEFLATED,
                    zipfile.ZIP_BZIP2,
                    zipfile.ZIP_LZMA,
                ):
                    raise NotImplementedError(f"Unsupported compression type {info.compress_type}")
            dest = Path(extract_dir).resolve()
            for member in zf.infolist():
                target = (dest / member.filename).resolve()
                if not str(target).startswith(str(dest) + os.sep) and target != dest:
                    raise RuntimeError(f"Unsafe path in archive: {member.filename}")
            zf.extractall(dest)
        return
    except (NotImplementedError, RuntimeError):
        # Unsupported compression or AES encryption — fall through to 7z
        pass

    # Fallback: use 7z (handles AES encryption, deflate64, etc.)
    try:
        result = subprocess.run(
            ["7z", "x", str(zip_path), f"-o{extract_dir}", "-phacktheblue", "-y"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            # Try without password
            result = subprocess.run(
                ["7z", "x", str(zip_path), f"-o{extract_dir}", "-y"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode != 0:
                raise RuntimeError(f"7z extraction failed: {result.stderr.strip()}")
    except subprocess.TimeoutExpired:
        raise RuntimeError("7z extraction timed out after 120s")
