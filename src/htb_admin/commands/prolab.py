"""ProLab management commands."""

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.api.prolabs import ProLabAPI
from htb_admin.utils.formatters import (
    print_error,
    print_prolab_info,
    print_prolab_progress,
    print_prolab_table,
    print_success,
    print_warning,
)

console = Console()
app = typer.Typer(
    help="ProLab management commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command("list")
def list_prolabs(
    active_only: bool = typer.Option(
        False, "--active", "-a", help="Show only active prolabs"
    ),
) -> None:
    """List available prolabs."""
    try:
        with HTBClient() as client:
            prolab_api = ProLabAPI(client)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description="Fetching prolabs...", total=None)
                prolabs = prolab_api.list_prolabs()

            if not prolabs:
                print_warning("No prolabs found")
                raise typer.Exit(0)

            # Filter if requested
            if active_only:
                prolabs = [p for p in prolabs if p.is_active]

            print_prolab_table(prolabs)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to list prolabs: {str(e)}")
        raise typer.Exit(1)


@app.command()
def info(
    prolab_name_or_id: str = typer.Argument(..., help="ProLab name or ID"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
) -> None:
    """Display detailed prolab information."""
    try:
        with HTBClient() as client:
            prolab_api = ProLabAPI(client)

            # Try to parse as ID first
            prolab_id = None
            prolab = None

            if prolab_name_or_id.isdigit():
                prolab_id = int(prolab_name_or_id)

                if debug:
                    console.print(f"[dim]Searching by ID: {prolab_id}[/dim]")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Fetching prolab info for ID {prolab_id}...", total=None
                    )
                    prolab = prolab_api.get_prolab_detailed(prolab_id)
            else:
                if debug:
                    console.print(f"[dim]Searching by name: {prolab_name_or_id}[/dim]")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Searching for prolab '{prolab_name_or_id}'...", total=None
                    )
                    base_prolab = prolab_api.search_prolab(prolab_name_or_id)

                if not base_prolab:
                    print_error(f"ProLab '{prolab_name_or_id}' not found")
                    raise typer.Exit(1)

                # Get detailed information, preserving fields from list response
                prolab_id = base_prolab.id
                prolab = prolab_api.get_prolab_detailed(prolab_id, base_prolab=base_prolab)

            print_prolab_info(prolab, debug=debug)

            if debug:
                import json

                console.print("\n[cyan]Raw API Response:[/cyan]")
                raw_data = client.get(f"/prolab/{prolab_id}/info")
                console.print(json.dumps(raw_data, indent=2, default=str))

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get prolab info: {str(e)}")
        if debug:
            import traceback

            console.print(traceback.format_exc())
        raise typer.Exit(1)


@app.command()
def status(
    prolab_name_or_id: str = typer.Argument(..., help="ProLab name or ID"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
) -> None:
    """Display your status and progress in a prolab."""
    try:
        with HTBClient() as client:
            prolab_api = ProLabAPI(client)

            # Resolve prolab ID
            prolab_id = None
            prolab = None

            if prolab_name_or_id.isdigit():
                prolab_id = int(prolab_name_or_id)
            else:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress_spinner:
                    progress_spinner.add_task(
                        description=f"Searching for prolab '{prolab_name_or_id}'...", total=None
                    )
                    prolab = prolab_api.search_prolab(prolab_name_or_id)

                if not prolab:
                    print_error(f"ProLab '{prolab_name_or_id}' not found")
                    raise typer.Exit(1)

                prolab_id = prolab.id

            # Fetch progress and flags
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress_spinner:
                progress_spinner.add_task(description="Fetching progress...", total=None)

                # Get prolab info for name
                if not prolab:
                    prolab = prolab_api.get_prolab_info(prolab_id)

                prolab_progress = prolab_api.get_prolab_progress(prolab_id)
                flags = prolab_api.get_prolab_flags(prolab_id)

            print_prolab_progress(prolab, prolab_progress, flags, debug=debug)

            if debug:
                import json

                console.print("\n[cyan]Raw Progress Response:[/cyan]")
                raw_data = client.get(f"/prolab/{prolab_id}/progress")
                console.print(json.dumps(raw_data, indent=2, default=str))

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get prolab progress: {str(e)}")
        if debug:
            import traceback

            console.print(traceback.format_exc())
        raise typer.Exit(1)


@app.command()
def reset(
    prolab_name_or_id: str = typer.Argument(..., help="ProLab name or ID"),
    confirm: bool = typer.Option(
        False, "--yes", "-y", help="Skip confirmation prompt"
    ),
) -> None:
    """Request a reset for a prolab."""
    try:
        with HTBClient() as client:
            prolab_api = ProLabAPI(client)

            # Resolve prolab ID
            prolab_id = None
            prolab = None

            if prolab_name_or_id.isdigit():
                prolab_id = int(prolab_name_or_id)
                # Get prolab info for confirmation
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Fetching prolab info...", total=None)
                    prolab = prolab_api.get_prolab_info(prolab_id)
            else:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Searching for prolab '{prolab_name_or_id}'...", total=None
                    )
                    prolab = prolab_api.search_prolab(prolab_name_or_id)

                if not prolab:
                    print_error(f"ProLab '{prolab_name_or_id}' not found")
                    raise typer.Exit(1)

                prolab_id = prolab.id

            # Confirm reset
            if not confirm:
                console.print(
                    f"\n[yellow]You are about to reset ProLab: [bold]{prolab.name}[/bold][/yellow]"
                )
                console.print("[dim]This will reset machines in the lab environment.[/dim]\n")

                confirmed = typer.confirm("Are you sure you want to proceed?")
                if not confirmed:
                    print_warning("Reset cancelled")
                    raise typer.Exit(0)

            # Perform reset
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description=f"Requesting reset for {prolab.name}...", total=None)
                success = prolab_api.reset_prolab(prolab_id)

            if success:
                print_success(f"Reset requested for ProLab '{prolab.name}'")
            else:
                print_warning("Reset request sent, but status is unclear")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to reset prolab: {str(e)}")
        raise typer.Exit(1)


@app.command()
def submit(
    flag: str = typer.Argument(..., help="Flag to submit"),
    prolab_name_or_id: str = typer.Argument(..., help="ProLab name or ID"),
) -> None:
    """Submit a flag for a prolab."""
    try:
        with HTBClient() as client:
            prolab_api = ProLabAPI(client)

            # Resolve prolab ID
            prolab_id = None
            prolab = None

            if prolab_name_or_id.isdigit():
                prolab_id = int(prolab_name_or_id)
                # Get prolab info for display
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Fetching prolab info...", total=None)
                    prolab = prolab_api.get_prolab_info(prolab_id)
            else:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Searching for prolab '{prolab_name_or_id}'...", total=None
                    )
                    prolab = prolab_api.search_prolab(prolab_name_or_id)

                if not prolab:
                    print_error(f"ProLab '{prolab_name_or_id}' not found")
                    raise typer.Exit(1)

                prolab_id = prolab.id

            # Submit the flag
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(
                    description=f"Submitting flag for {prolab.name}...", total=None
                )
                success, message, flag_name = prolab_api.submit_flag(prolab_id, flag)

            if success:
                if flag_name:
                    print_success(f"{message} - {flag_name}")
                else:
                    print_success(message)
            else:
                print_error(message)
                raise typer.Exit(1)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to submit flag: {str(e)}")
        raise typer.Exit(1)
