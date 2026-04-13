"""Scheduler utilities for wait-for-release functionality."""

import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from rich.console import Console
from rich.live import Live
from rich.table import Table

from htb_admin.utils.formatters import format_datetime_local, print_debug

if TYPE_CHECKING:
    from htb_admin.models.machine import Machine

console = Console()


class ReleaseScheduler:
    """Scheduler for waiting until machine release time."""

    def __init__(self, release_time: datetime):
        """
        Initialize scheduler with release time.

        Args:
            release_time: UTC datetime when machine will be released
        """
        self.release_time = release_time
        self._cancelled = False

    def wait_for_release(
        self,
        machine_name: str,
        callback: Callable[[], None] | None = None,
        daemon: bool = False,
    ) -> bool:
        """
        Wait until release time with live countdown.

        Args:
            machine_name: Name of machine being released
            callback: Optional callback to execute when release time is reached
            daemon: Run in background mode (no interactive countdown)

        Returns:
            True if successfully waited, False if cancelled or error
        """
        # Ensure release_time is timezone-aware (UTC)
        if self.release_time.tzinfo is None:
            release_time = self.release_time.replace(tzinfo=timezone.utc)
        else:
            release_time = self.release_time

        now = datetime.now(timezone.utc)

        # Check if release time is in the past
        if release_time <= now:
            print_debug(
                f"Release time {release_time.isoformat()} is in the past, spawning immediately"
            )
            console.print(
                "[yellow]Warning:[/yellow] Release time is in the past. Spawning immediately..."
            )
            return True

        # Calculate time until release
        time_until_release = (release_time - now).total_seconds()
        print_debug(
            f"Time until release: {self._format_duration(time_until_release)} ({time_until_release:.0f}s)"
        )

        # Convert to user's configured timezone for display
        local_time_str = format_datetime_local(release_time)
        console.print(
            f"\n[bold cyan]Machine '{machine_name}' releases at:[/bold cyan] "
            f"[yellow]{local_time_str}[/yellow]"
        )

        if daemon:
            # Background mode - just sleep
            print_debug(f"Daemon mode: sleeping {time_until_release:.0f}s until release")
            console.print(
                f"[dim]Running in background mode. Waiting {self._format_duration(time_until_release)}...[/dim]"
            )
            time.sleep(time_until_release)
            return True

        # Interactive countdown mode
        print_debug("Starting interactive countdown display")
        try:
            self._show_countdown(machine_name, release_time)
            print_debug("Release time reached")
            return True
        except KeyboardInterrupt:
            print_debug("Countdown cancelled by user (KeyboardInterrupt)")
            console.print("\n[yellow]Countdown cancelled by user[/yellow]")
            self._cancelled = True
            return False

    def _show_countdown(self, machine_name: str, release_time: datetime) -> None:
        """
        Show live countdown until release time.

        Args:
            machine_name: Name of machine being released
            release_time: UTC datetime when machine will be released
        """
        with Live(
            self._generate_countdown_table(machine_name, release_time),
            console=console,
            refresh_per_second=2,
        ) as live:
            while True:
                now = datetime.now(timezone.utc)
                remaining = (release_time - now).total_seconds()

                if remaining <= 0:
                    # Release time reached!
                    break

                # Update the display
                live.update(self._generate_countdown_table(machine_name, release_time))

                # Sleep for a short interval
                time.sleep(0.5)

        # Show final message
        console.print(
            f"\n[bold green]Release time reached! Spawning {machine_name}...[/bold green]\n"
        )

    def _generate_countdown_table(self, machine_name: str, release_time: datetime) -> Table:
        """
        Generate countdown table for display.

        Args:
            machine_name: Name of machine being released
            release_time: UTC datetime when machine will be released

        Returns:
            Rich Table with countdown information
        """
        now = datetime.now(timezone.utc)
        remaining = (release_time - now).total_seconds()

        table = Table.grid(padding=1)
        table.add_column(style="cyan", justify="right")
        table.add_column(style="white")

        if remaining > 0:
            countdown = self._format_duration(remaining)
            table.add_row("Time Remaining:", f"[bold green]{countdown}[/bold green]")
        else:
            table.add_row("Status:", "[bold green]SPAWNING NOW![/bold green]")

        return table

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """
        Format duration in seconds to human-readable string.

        Args:
            seconds: Duration in seconds

        Returns:
            Formatted string (e.g., "2h 15m 30s")
        """
        if seconds <= 0:
            return "0s"

        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)

        parts = []
        if hours > 0:
            parts.append(f"{hours}h")
        if minutes > 0:
            parts.append(f"{minutes}m")
        if secs > 0 or not parts:  # Always show seconds if no other unit
            parts.append(f"{secs}s")

        return " ".join(parts)


def parse_release_time(time_str: str) -> datetime:
    """
    Parse release time string to datetime.

    Supports formats:
    - "YYYY-MM-DD HH:MM:SS"
    - "YYYY-MM-DD HH:MM"
    - ISO format

    Args:
        time_str: Time string to parse

    Returns:
        Parsed datetime in UTC

    Raises:
        ValueError: If time string cannot be parsed
    """
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(time_str, fmt)
            # Ensure it's UTC
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue

    # Try ISO format as fallback
    try:
        dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    raise ValueError(
        f"Unable to parse release time: {time_str}\n"
        f"Supported formats: YYYY-MM-DD HH:MM:SS, YYYY-MM-DD HH:MM, ISO format"
    )


def get_release_time_from_api(machine: "Machine") -> datetime | None:
    """
    Extract release time from machine object.

    Args:
        machine: Machine object from API

    Returns:
        Release datetime in UTC, or None if not available
    """
    # Check for release date field (HTB API typically has this)
    if hasattr(machine, "release") and machine.release:
        release_value = machine.release
        print_debug(f"Found 'release' field: {release_value} (type={type(release_value).__name__})")

        # If it's already a datetime object, return it
        if isinstance(release_value, datetime):
            # Ensure it's timezone-aware (UTC)
            if release_value.tzinfo is None:
                return release_value.replace(tzinfo=timezone.utc)
            return release_value.astimezone(timezone.utc)

        # Otherwise try to parse as string
        try:
            return parse_release_time(release_value)
        except ValueError:
            pass

    # Check for release_date field (used by Sherlock model)
    if hasattr(machine, "release_date") and machine.release_date:
        release_value = machine.release_date
        print_debug(
            f"Found 'release_date' field: {release_value} (type={type(release_value).__name__})"
        )
        if isinstance(release_value, datetime):
            if release_value.tzinfo is None:
                return release_value.replace(tzinfo=timezone.utc)
            return release_value.astimezone(timezone.utc)
        try:
            return parse_release_time(release_value)
        except ValueError:
            pass

    # Check for release_at field
    if hasattr(machine, "release_at") and machine.release_at:
        release_str = machine.release_at
        print_debug(f"Found 'release_at' field: {release_str}")
        try:
            return parse_release_time(release_str)
        except ValueError:
            pass

    # Check for created_at / published_at as fallback
    if hasattr(machine, "published_at") and machine.published_at:
        print_debug(f"Falling back to 'published_at' field: {machine.published_at}")
        try:
            return parse_release_time(machine.published_at)
        except ValueError:
            pass

    print_debug("No release time field found on machine object")
    return None
