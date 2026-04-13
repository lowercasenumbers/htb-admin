"""Main CLI application."""

import typer
from rich.console import Console

from htb_admin import __version__

# Import command modules
from htb_admin.commands import challenge, config_cmd, machine, prolab, sherlock, team, user, vpn

console = Console()

# Create main app
app = typer.Typer(
    name="htb-admin",
    help="HackTheBox administration and automation tool",
    add_completion=True,
    rich_markup_mode="rich",
    context_settings={"help_option_names": ["-h", "--help"]},
)

# Add subcommands
app.add_typer(machine.app, name="machine", help="Machine management commands")
app.add_typer(challenge.app, name="challenge", help="Challenge management commands")
app.add_typer(prolab.app, name="prolab", help="ProLab management commands")
app.add_typer(sherlock.app, name="sherlock", help="Sherlock management commands")
app.add_typer(user.app, name="user", help="User information commands")
app.add_typer(team.app, name="team", help="Team information commands")
app.add_typer(config_cmd.app, name="config", help="Configuration management")
app.add_typer(vpn.app, name="vpn", help="VPN server management and config download")


@app.command()
def init() -> None:
    """Initialize htb-admin configuration and authentication."""
    from htb_admin.commands.init_cmd import run_init

    run_init()


@app.command()
def version() -> None:
    """Show version information."""
    console.print(f"htb-admin version {__version__}")


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version_flag: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version and exit",
        is_eager=True,
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Enable verbose debug output for all API calls and steps",
    ),
) -> None:
    """
    HackTheBox Admin - HTB administration and automation tool.

    Run 'htb-admin --help' for more information.
    """
    if version_flag:
        console.print(f"htb-admin version {__version__}")
        raise typer.Exit(0)

    # Enable debug output if requested
    if debug:
        import logging

        from htb_admin.utils.formatters import enable_debug

        enable_debug()
        logging.basicConfig(level=logging.DEBUG, format="%(name)s: %(message)s")

    # Check for sudo/root permissions
    from htb_admin.utils.permissions import has_root_permissions

    # Store permission status in context for commands to access
    ctx.ensure_object(dict)
    ctx.obj["has_root"] = has_root_permissions()
    ctx.obj["debug"] = debug

    # If no command provided, show help
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())


if __name__ == "__main__":
    app()
