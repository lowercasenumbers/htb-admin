"""Initialize command."""

import questionary
from rich.console import Console

from htb_admin.api.client import HTBClient
from htb_admin.config import get_config_dir, load_config, save_config, set_api_token
from htb_admin.utils.formatters import print_error, print_info, print_success

console = Console()


def run_init() -> None:
    """Run initialization wizard."""
    console.print("\n[bold]HTB Admin Initialization[/bold]\n")

    print_info("This wizard will help you set up htb-admin")

    # Get API token
    console.print("\n[bold]Step 1: API Authentication[/bold]")
    print_info("You need an API token from HackTheBox")
    print_info("Get your token from: https://app.hackthebox.com/profile/settings")

    token = questionary.password("Enter your HTB API token:").ask()

    if not token:
        print_error("API token is required")
        return

    # Trim accidental whitespace/newlines pasted from the browser, then
    # sanity-check shape: HTB tokens are JWT-ish strings — no whitespace,
    # printable ASCII, and at least somewhat long.
    token = token.strip()
    if not token or any(c.isspace() for c in token) or not token.isascii():
        print_error("API token contains whitespace or non-ASCII characters")
        return
    if len(token) < 20:
        print_error("API token looks too short — copy the full token from your HTB profile")
        return

    # Test the token
    console.print("\n[dim]Testing API connection...[/dim]")

    try:
        client = HTBClient(token=token)
        if client.test_connection():
            print_success("API connection successful!")

            # Save token
            set_api_token(token)

            # Get user info
            from htb_admin.api.users import UserAPI

            user_api = UserAPI(client)
            user = user_api.get_current_user()

            console.print(f"\n[green]Welcome, {user.name}![/green]")
            console.print(f"Rank: {user.rank or 'N/A'}")
            console.print(f"Points: {user.points}")

        else:
            print_error("Failed to connect to HTB API")
            return

        client.close()

    except Exception as e:
        print_error(f"Authentication failed: {str(e)}")
        return

    # Configure settings
    console.print("\n[bold]Step 2: Configuration[/bold]")

    config = load_config()

    # Auto-update hosts
    auto_hosts = questionary.confirm(
        "Automatically update /etc/hosts when spawning machines?",
        default=True,
    ).ask()

    if auto_hosts is not None:
        config.hosts.auto_update = auto_hosts

    # Enable hooks
    enable_hooks = questionary.confirm(
        "Enable automation hooks?",
        default=True,
    ).ask()

    if enable_hooks is not None:
        config.hooks.enabled = enable_hooks

        if enable_hooks:
            print_info("You can configure hooks in the config file later")
            print_info(f"Config location: {get_config_dir() / 'config.yaml'}")

    # Notifications
    enable_notifications = questionary.confirm(
        "Enable desktop notifications?",
        default=True,
    ).ask()

    if enable_notifications is not None:
        config.notifications.enabled = enable_notifications

    # Save configuration
    save_config(config)

    console.print("\n[bold green]✓ Setup complete![/bold green]")
    console.print(f"\nConfiguration saved to: {get_config_dir() / 'config.yaml'}")
    console.print("\nYou can now use htb-admin commands:")
    console.print("  htb-admin machine start <machine-name>")
    console.print("  htb-admin info user")
    console.print("  htb-admin machine list\n")
