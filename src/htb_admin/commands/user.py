"""User information commands."""

import json

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAuthenticationError, HTBClient
from htb_admin.api.users import UserAPI
from htb_admin.utils.formatters import (
    print_error,
    print_info,
    print_user_content,
    print_user_info,
    print_warning,
)

console = Console()
app = typer.Typer(
    help="User information commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command()
def info(
    username: str | None = typer.Argument(None, help="Username (leave empty for current user)"),
    debug: bool = typer.Option(False, "--debug", help="Show debug information"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table, json"),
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
                    progress.add_task(
                        description=f"Fetching user info for '{username}'...", total=None
                    )

                    # Try to search for user
                    user_obj = user_api.search_user(username)

                    if not user_obj:
                        print_error(f"User '{username}' not found")

                        if debug:
                            print_info("\nAttempting direct API calls for debugging...")

                            # Try to debug what endpoints are available
                            endpoints_to_try: list[tuple[str, dict | None]] = [
                                ("/search/fetch", {"query": username}),
                                (f"/user/profile/basic/{username}", None),
                            ]

                            for endpoint, params in endpoints_to_try:
                                try:
                                    label = endpoint if not params else f"{endpoint}?{params}"
                                    console.print(f"\n[cyan]Trying: {label}[/cyan]")
                                    # Make raw request
                                    response = client.get(endpoint, params=params)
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

            if output == "json":
                data = user_obj.model_dump()
                user_content = user_api.get_user_content(user_obj.id)
                data["content"] = user_content.model_dump() if user_content else None
                print(json.dumps(data, indent=2, default=str))
                return

            print_user_info(user_obj)

            # Fetch and display created content
            user_content = user_api.get_user_content(user_obj.id)
            if user_content and user_content.has_content:
                print_user_content(user_content)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to get user info: {str(e)}")
        if debug:
            import traceback

            console.print(traceback.format_exc())
        raise typer.Exit(1)
