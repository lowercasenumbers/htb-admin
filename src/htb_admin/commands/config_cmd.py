"""Configuration management commands."""


from typing import Any

import typer
import yaml
from pydantic import ValidationError
from rich.console import Console

from htb_admin.config import (
    get_config_file,
    get_config_value,
    load_config,
    set_config_value,
)
from htb_admin.utils.formatters import print_error, print_info, print_success

console = Console()
app = typer.Typer(
    help="Configuration management",
    context_settings={"help_option_names": ["-h", "--help"]},
)


@app.command()
def show() -> None:
    """Show all configuration."""
    try:
        config = load_config()
        config_dict = config.model_dump()

        # Remove sensitive data
        if "api" in config_dict and "token" in config_dict["api"]:
            config_dict["api"]["token"] = "***stored in keyring***"

        console.print("\n[bold]Current Configuration:[/bold]\n")
        console.print(yaml.dump(config_dict, default_flow_style=False, sort_keys=False))

        config_file = get_config_file()
        print_info(f"Config file: {config_file}")

    except Exception as e:
        print_error(f"Failed to load configuration: {str(e)}")
        raise typer.Exit(1)


@app.command()
def get(
    key: str = typer.Argument(..., help="Configuration key (e.g., 'hosts.auto_update')"),
) -> None:
    """Get a configuration value."""
    try:
        value = get_config_value(key)

        if value is None:
            print_error(f"Configuration key '{key}' not found")
            raise typer.Exit(1)

        console.print(f"\n[cyan]{key}[/cyan] = {value}\n")

    except Exception as e:
        print_error(f"Failed to get configuration value: {str(e)}")
        raise typer.Exit(1)


@app.command(name="set")
def set_value(
    key: str = typer.Argument(..., help="Configuration key"),
    value: str = typer.Argument(..., help="Value to set"),
) -> None:
    """Set a configuration value."""
    try:
        # Try to parse value as appropriate type
        parsed_value: Any = value

        if value.lower() == "true":
            parsed_value = True
        elif value.lower() == "false":
            parsed_value = False
        elif value.isdigit():
            parsed_value = int(value)
        elif value.replace(".", "").isdigit():
            parsed_value = float(value)

        set_config_value(key, parsed_value)
        print_success(f"Configuration updated: {key} = {parsed_value}")

    except ValidationError as e:
        # Surface the field-level validation error rather than a generic message
        # so users see exactly which field/type they got wrong.
        print_error(f"Invalid value for {key!r}: {e.errors()[0].get('msg', str(e))}")
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to set configuration value: {str(e)}")
        raise typer.Exit(1)
