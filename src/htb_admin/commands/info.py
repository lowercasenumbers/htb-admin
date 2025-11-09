"""Information gathering commands."""

import json

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.api.machines import MachineAPI
from htb_admin.api.teams import TeamAPI
from htb_admin.api.users import UserAPI
from htb_admin.utils.formatters import (
    print_error,
    print_info,
    print_machine_detailed,
    print_team_info,
    print_user_info,
    print_warning,
)

console = Console()
app = typer.Typer(
    help="Information gathering commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command()
def user(
    username: str | None = typer.Argument(None, help="Username (leave empty for current user)"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
) -> None:
    """Display user information."""
    try:
        with HTBClient() as client:
            user_api = UserAPI(client)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                if username:
                    progress.add_task(description=f"Fetching user info for '{username}'...", total=None)

                    # Try to search for user
                    user_obj = user_api.search_user(username)

                    if not user_obj:
                        print_error(f"User '{username}' not found")

                        if debug:
                            print_info("\nAttempting direct API calls for debugging...")

                            # Try to debug what endpoints are available
                            endpoints_to_try = [
                                f"/search/fetch?query={username}",
                                f"/user/profile/basic/{username}",
                            ]

                            for endpoint in endpoints_to_try:
                                try:
                                    console.print(f"\n[cyan]Trying: {endpoint}[/cyan]")
                                    # Make raw request
                                    response = client.get(endpoint)
                                    console.print(json.dumps(response, indent=2, default=str))
                                except Exception as e:
                                    console.print(f"[red]Error: {str(e)}[/red]")
                        else:
                            print_warning("Try with --debug flag to see more information")
                            print_info("Note: HTB API v4 might require user ID instead of username")

                        raise typer.Exit(1)
                else:
                    progress.add_task(description="Fetching your user info...", total=None)
                    user_obj = user_api.get_current_user()

            print_user_info(user_obj)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get user info: {str(e)}")
        if debug:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(1)


@app.command()
def machine(
    machine_name_or_id: str = typer.Argument(..., help="Machine name or ID"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
) -> None:
    """Display detailed machine information including bloods."""
    try:
        with HTBClient() as client:
            machine_api = MachineAPI(client)

            # Try to parse as ID first
            machine_id = None
            machine_obj = None

            if machine_name_or_id.isdigit():
                machine_id = int(machine_name_or_id)

                if debug:
                    print_info(f"Searching by ID: {machine_id}")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description=f"Fetching machine info for ID {machine_id}...", total=None)
                    machine_detailed = machine_api.get_machine_detailed(machine_id)
            else:
                if debug:
                    print_info(f"Searching by name: {machine_name_or_id}")
                    print_info("Trying endpoints:")

                    endpoints_to_show = [
                        f"/machine/profile/{machine_name_or_id}",
                        f"/search/fetch?query={machine_name_or_id}",
                    ]

                    for endpoint in endpoints_to_show:
                        console.print(f"  • {endpoint}")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description=f"Searching for machine '{machine_name_or_id}'...", total=None)
                    machine_obj = machine_api.search_machine(machine_name_or_id)

                if not machine_obj:
                    print_error(f"Machine '{machine_name_or_id}' not found")

                    if debug:
                        print_info("\nDebug: Attempting direct API calls...")

                        # Try direct endpoints
                        test_endpoints = [
                            f"/machine/profile/{machine_name_or_id}",
                            f"/search/fetch?query={machine_name_or_id}",
                            f"/search?query={machine_name_or_id}",
                        ]

                        for endpoint in test_endpoints:
                            try:
                                console.print(f"\n[cyan]Trying: {endpoint}[/cyan]")
                                response = client.get(endpoint)
                                console.print(json.dumps(response, indent=2, default=str))
                            except Exception as e:
                                console.print(f"[red]Error: {str(e)}[/red]")

                    raise typer.Exit(1)

                machine_id = machine_obj.id

                # Get detailed information
                machine_detailed = machine_api.get_machine_detailed(machine_id)

            # Print detailed information
            print_machine_detailed(machine_detailed, debug=debug)

            if debug:
                # Show raw API response
                console.print("\n[cyan]Raw API Response for profile:[/cyan]")
                raw_data = client.get(f"/machine/profile/{machine_id}")
                console.print(json.dumps(raw_data, indent=2, default=str))

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get machine info: {str(e)}")
        if debug:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(1)


@app.command()
def team(
    team_name_or_id: str = typer.Argument(..., help="Team name or ID"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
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
                    progress.add_task(description=f"Fetching team info for ID {team_id}...", total=None)
                    team_obj = team_api.get_team_by_id(team_id)
            else:
                if debug:
                    print_info(f"Searching by name: {team_name_or_id}")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description=f"Searching for team '{team_name_or_id}'...", total=None)
                    team_obj = team_api.search_team(team_name_or_id)

                if not team_obj:
                    print_error(f"Team '{team_name_or_id}' not found")

                    if debug:
                        print_info("\nDebug: Attempting direct API calls...")

                        # Try direct endpoints
                        test_endpoints = [
                            f"/team/info/{team_name_or_id}",
                            f"/search/fetch?query={team_name_or_id}",
                        ]

                        for endpoint in test_endpoints:
                            try:
                                console.print(f"\n[cyan]Trying: {endpoint}[/cyan]")
                                response = client.get(endpoint)
                                console.print(json.dumps(response, indent=2, default=str))
                            except Exception as e:
                                console.print(f"[red]Error: {str(e)}[/red]")

                    raise typer.Exit(1)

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
