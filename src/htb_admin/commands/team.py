"""Team information commands."""

import json

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.api.teams import TeamAPI
from htb_admin.utils.formatters import (
    print_error,
    print_info,
    print_team_info,
)

console = Console()
app = typer.Typer(
    help="Team information commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command()
def info(
    team_name_or_id: str = typer.Argument(..., help="Team name or ID"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
) -> None:
    """Display detailed team information."""
    try:
        with HTBClient() as client:
            team_api = TeamAPI(client)

            # Try to parse as ID first
            team_id = None
            team_obj = None

            if team_name_or_id.isdigit():
                team_id = int(team_name_or_id)

                if debug:
                    print_info(f"Searching by ID: {team_id}")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Fetching team info for ID {team_id}...", total=None
                    )
                    team_obj = team_api.get_team_by_id(team_id)
            else:
                if debug:
                    print_info(f"Searching by name: {team_name_or_id}")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(
                        description=f"Searching for team '{team_name_or_id}'...", total=None
                    )
                    team_obj = team_api.search_team(team_name_or_id)

                if not team_obj:
                    print_error(f"Team '{team_name_or_id}' not found")

                    if debug:
                        print_info("\nDebug: Attempting direct API calls...")

                        # Try direct endpoints
                        test_endpoints: list[tuple[str, dict | None]] = [
                            (f"/team/info/{team_name_or_id}", None),
                            ("/search/fetch", {"query": team_name_or_id}),
                        ]

                        for endpoint, params in test_endpoints:
                            try:
                                label = endpoint if not params else f"{endpoint}?{params}"
                                console.print(f"\n[cyan]Trying: {label}[/cyan]")
                                response = client.get(endpoint, params=params)
                                console.print(json.dumps(response, indent=2, default=str))
                            except Exception as e:
                                console.print(f"[red]Error: {str(e)}[/red]")

                    raise typer.Exit(1)

            if output == "json":
                print(json.dumps(team_obj.model_dump(), indent=2, default=str))
                return

            # Print detailed information
            print_team_info(team_obj)

            if debug:
                # Show raw API response
                console.print("\n[cyan]Raw API Response:[/cyan]")
                raw_data = client.get(f"/team/info/{team_obj.id}")
                console.print(json.dumps(raw_data, indent=2, default=str))

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get team info: {str(e)}")
        if debug:
            import traceback

            console.print(traceback.format_exc())
        raise typer.Exit(1)
