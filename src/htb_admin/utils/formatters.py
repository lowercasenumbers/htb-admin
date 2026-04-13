"""Output formatting utilities."""

import json
import re
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import yaml
from rich.console import Console
from rich.table import Table
from rich.text import Text

from htb_admin.config import load_config

console = Console()

_debug_enabled = False


def enable_debug() -> None:
    """Enable debug output globally."""
    global _debug_enabled
    _debug_enabled = True


def is_debug_enabled() -> bool:
    """Check if debug output is enabled."""
    return _debug_enabled


def print_debug(message: str) -> None:
    """Print debug message. No-op when debug is disabled."""
    if _debug_enabled:
        console.print(f"[dim]\\[DEBUG] {message}[/dim]")


def html_to_plain_text(html: str) -> str:
    """
    Convert HTML to plain text for terminal display.

    Args:
        html: HTML string

    Returns:
        Plain text with basic formatting preserved
    """
    if not html:
        return ""

    text = html

    # Replace common block elements with newlines
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</p>", "\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</div>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</h[1-6]>", "\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</li>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</tr>", "\n", text, flags=re.IGNORECASE)

    # Convert list items to bullet points
    text = re.sub(r"<li[^>]*>", "  • ", text, flags=re.IGNORECASE)

    # Convert headers to emphasized text
    text = re.sub(r"<h[1-6][^>]*>", "\n", text, flags=re.IGNORECASE)

    # Handle bold/strong
    text = re.sub(r"<(b|strong)[^>]*>(.*?)</\1>", r"\2", text, flags=re.IGNORECASE | re.DOTALL)

    # Handle emphasis/italic
    text = re.sub(r"<(i|em)[^>]*>(.*?)</\1>", r"\2", text, flags=re.IGNORECASE | re.DOTALL)

    # Remove all remaining HTML tags
    text = re.sub(r"<[^>]+>", "", text)

    # Decode common HTML entities
    text = text.replace("&nbsp;", " ")
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&rsquo;", "'")
    text = text.replace("&lsquo;", "'")
    text = text.replace("&rdquo;", '"')
    text = text.replace("&ldquo;", '"')
    text = text.replace("&mdash;", "—")
    text = text.replace("&ndash;", "–")

    # Clean up whitespace
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"\r", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)  # Collapse horizontal whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)  # Max 2 consecutive newlines
    text = text.strip()

    return text


def get_difficulty_color(difficulty: str | int | None) -> str:
    """
    Get color for difficulty level.

    Args:
        difficulty: Difficulty level (string, int, or None)

    Returns:
        Color name
    """
    if difficulty is None:
        return "white"

    # Convert to string if it's an int
    if isinstance(difficulty, int):
        difficulty = str(difficulty)

    difficulty_lower = difficulty.lower()
    if difficulty_lower == "easy":
        return "green"
    elif difficulty_lower == "medium":
        return "yellow"
    elif difficulty_lower == "hard":
        return "red"
    elif difficulty_lower == "insane":
        return "magenta"
    else:
        return "white"


def format_difficulty_text(difficulty: str | int | None) -> str:
    """
    Format difficulty text for display.

    Args:
        difficulty: Difficulty level (string, int, or None)

    Returns:
        Formatted difficulty string
    """
    if difficulty is None:
        return "Unknown"

    # Convert to string if it's an int
    if isinstance(difficulty, int):
        return str(difficulty)

    return difficulty.capitalize()


def format_datetime_local(dt: datetime | None, format_str: str = "%Y-%m-%d %H:%M:%S %Z") -> str:
    """
    Convert UTC datetime to user's local timezone and format it.

    Args:
        dt: Datetime object (assumed to be in UTC)
        format_str: strftime format string

    Returns:
        Formatted datetime string in user's timezone
    """
    if not dt:
        return "N/A"

    config = load_config()
    user_tz = config.preferences.timezone

    try:
        # Ensure datetime is timezone-aware (UTC)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        # Convert to user's timezone
        local_tz = ZoneInfo(user_tz)
        local_dt = dt.astimezone(local_tz)

        return local_dt.strftime(format_str)
    except Exception:
        # Fallback to UTC if timezone conversion fails
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime(format_str.replace("%Z", "UTC"))


def format_countdown(release_time: datetime) -> str:
    """
    Format time remaining until release as a countdown.

    Args:
        release_time: Future release datetime

    Returns:
        Formatted countdown string (e.g., "2 days, 3 hours")
    """
    # Use timezone-aware datetime to match release_time
    now = datetime.now(timezone.utc)
    time_diff = release_time - now

    # Total seconds remaining
    total_seconds = int(time_diff.total_seconds())

    if total_seconds <= 0:
        return ""

    # Calculate time components
    days = total_seconds // 86400
    hours = (total_seconds % 86400) // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60

    # Build countdown string
    parts = []

    if days > 0:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    elif hours > 0:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    elif minutes > 0:
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    else:
        parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")

    return ", ".join(parts)


def format_output(data: Any, output_format: str = "table") -> None:
    """
    Format and print output based on configured format.

    Args:
        data: Data to format
        output_format: Output format (table, json, yaml)
    """
    config = load_config()
    fmt = output_format or config.preferences.output_format

    if fmt == "json":
        if isinstance(data, (dict, list)):
            print(json.dumps(data, indent=2, default=str))
        else:
            print(json.dumps({"data": str(data)}, indent=2))
    elif fmt == "yaml":
        if isinstance(data, (dict, list)):
            print(yaml.dump(data, default_flow_style=False))
        else:
            print(yaml.dump({"data": str(data)}, default_flow_style=False))
    else:
        # Table format (default) - should be implemented by caller
        console.print(data)


def print_machine_table(machines: list[Any]) -> None:
    """
    Print machines in a formatted table.

    Args:
        machines: List of Machine objects
    """
    table = Table(title="Machines")

    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("OS", style="blue")
    table.add_column("Difficulty", no_wrap=True)
    table.add_column("Points", justify="right")
    table.add_column("Status", style="green")
    table.add_column("IP", style="yellow")

    for machine in machines:
        difficulty_color = get_difficulty_color(machine.difficulty)
        difficulty_text = Text(format_difficulty_text(machine.difficulty), style=difficulty_color)

        status = "Active" if machine.is_active else "Retired"
        status_color = "green" if machine.is_active else "dim"

        table.add_row(
            str(machine.id),
            machine.name,
            machine.os,
            difficulty_text,
            str(machine.points),
            Text(status, style=status_color),
            machine.ip or "-",
        )

    console.print(table)


def print_machine_info(machine: Any, active_instance: Any | None = None) -> None:
    """
    Print detailed machine information.

    Args:
        machine: Machine object
        active_instance: Optional MachineInstance object if machine is currently active
    """
    difficulty_color = get_difficulty_color(machine.difficulty)

    console.print(f"\n[bold]Machine: {machine.name}[/bold]")
    console.print(f"ID: {machine.id}")
    console.print(f"OS: [blue]{machine.os}[/blue]")
    console.print(
        f"Difficulty: [{difficulty_color}]{format_difficulty_text(machine.difficulty)}[/{difficulty_color}]"
    )
    console.print(f"Points: {machine.points}")
    console.print(
        f"Status: {'[green]Active[/green]' if machine.is_active else '[dim]Retired[/dim]'}"
    )

    # Show active instance information if available
    if active_instance:
        console.print("\n[bold green]Currently Active:[/bold green]")
        console.print(f"IP: [yellow]{active_instance.ip}[/yellow]")

        if active_instance.expires_at:
            # Calculate time remaining
            now = datetime.now(timezone.utc)
            # Make expires_at timezone-aware if it isn't
            expires_at = active_instance.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)

            time_remaining = expires_at - now
            total_seconds = int(time_remaining.total_seconds())

            if total_seconds > 0:
                # Calculate hours and minutes
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60

                time_str = []
                if hours > 0:
                    time_str.append(f"{hours} hour{'s' if hours != 1 else ''}")
                if minutes > 0:
                    time_str.append(f"{minutes} minute{'s' if minutes != 1 else ''}")

                time_display = ", ".join(time_str) if time_str else "less than 1 minute"
                console.print(f"Time Remaining: [cyan]{time_display}[/cyan]")
            else:
                console.print("Time Remaining: [red]Expired[/red]")

            console.print(f"Expires At: {format_datetime_local(active_instance.expires_at)}")
        console.print()
    elif machine.ip:
        console.print(f"IP: [yellow]{machine.ip}[/yellow]")

    if machine.release:
        countdown = format_countdown(machine.release)
        if countdown:
            console.print(f"Releases in: [cyan]{countdown}[/cyan]")
            console.print(f"Release time: {format_datetime_local(machine.release)}")
        else:
            console.print(f"Released: {format_datetime_local(machine.release)}")

    if machine.user_owns > 0 or machine.root_owns > 0:
        console.print(f"User Owns: {machine.user_owns}")
        console.print(f"Root Owns: {machine.root_owns}")

    if machine.maker:
        maker_name = machine.maker.get("name", "Unknown")
        console.print(f"Creator: {maker_name}")

    console.print()


def print_machine_detailed(
    machine: Any, debug: bool = False, recent_activity: list[dict] | None = None
) -> None:
    """
    Print detailed machine information including bloods and recent activity.

    Args:
        machine: Machine object
        debug: Show debug information
        recent_activity: Optional list of recent activity entries
    """
    from rich.panel import Panel
    from rich.table import Table

    difficulty_color = get_difficulty_color(machine.difficulty)

    # Main header
    console.print(f"\n[bold cyan]═══ {machine.name} ═══[/bold cyan]\n")

    # Basic Information Panel
    basic_info = Table.grid(padding=(0, 2))
    basic_info.add_column(style="cyan", justify="right")
    basic_info.add_column()

    basic_info.add_row("ID:", str(machine.id))
    basic_info.add_row("Name:", f"[bold]{machine.name}[/bold]")
    basic_info.add_row("OS:", f"[blue]{machine.os}[/blue]")
    basic_info.add_row(
        "Difficulty:", Text(format_difficulty_text(machine.difficulty), style=difficulty_color)
    )
    basic_info.add_row("Points:", str(machine.points))
    basic_info.add_row(
        "Status:", "[green]Active[/green]" if machine.is_active else "[dim]Retired[/dim]"
    )

    if machine.ip:
        basic_info.add_row("IP:", f"[yellow]{machine.ip}[/yellow]")

    if machine.release:
        countdown = format_countdown(machine.release)
        if countdown:
            basic_info.add_row("Releases in:", f"[cyan]{countdown}[/cyan]")
            basic_info.add_row("Release time:", format_datetime_local(machine.release))
        else:
            basic_info.add_row("Released:", format_datetime_local(machine.release))

    if machine.retired_date:
        basic_info.add_row("Retired:", format_datetime_local(machine.retired_date))

    console.print(Panel(basic_info, title="[bold]Basic Information[/bold]", border_style="cyan"))

    # Creator Information
    if machine.maker:
        creator_info = Table.grid(padding=(0, 2))
        creator_info.add_column(style="cyan", justify="right")
        creator_info.add_column()

        maker_name = machine.maker.get("name", "Unknown")
        creator_info.add_row("Creator:", maker_name)

        if machine.maker2:
            maker2_name = machine.maker2.get("name", "Unknown")
            creator_info.add_row("Co-Creator:", maker2_name)

        console.print(Panel(creator_info, title="[bold]Creators[/bold]", border_style="cyan"))

    # Blood Information (First Bloods)
    if machine.user_blood or machine.root_blood:
        blood_table = Table(show_header=True, header_style="bold cyan", border_style="red")
        blood_table.add_column("Type", style="yellow")
        blood_table.add_column("User", style="red bold")
        blood_table.add_column("Time", style="magenta")

        if machine.user_blood:
            blood = machine.user_blood
            username = "Unknown"
            if blood.user and isinstance(blood.user, dict):
                username = blood.user.get("name", "Unknown")
            elif blood.username:
                username = blood.username

            time_str = format_datetime_local(blood.created_at) if blood.created_at else "N/A"

            blood_table.add_row(
                "[yellow]User Blood[/yellow]", f"[red bold]{username}[/red bold]", time_str
            )

        if machine.root_blood:
            blood = machine.root_blood
            username = "Unknown"
            if blood.user and isinstance(blood.user, dict):
                username = blood.user.get("name", "Unknown")
            elif blood.username:
                username = blood.username

            time_str = format_datetime_local(blood.created_at) if blood.created_at else "N/A"

            blood_table.add_row(
                "[red]Root Blood[/red]", f"[red bold]{username}[/red bold]", time_str
            )

        console.print(
            Panel(blood_table, title="[bold red]First Bloods 🩸[/bold red]", border_style="red")
        )

    # Statistics
    stats_info = Table.grid(padding=(0, 2))
    stats_info.add_column(style="cyan", justify="right")
    stats_info.add_column()

    stats_info.add_row("User Owns:", f"[green]{machine.user_owns}[/green]")
    stats_info.add_row("Root Owns:", f"[red]{machine.root_owns}[/red]")

    if machine.stars is not None:
        stars_display = "⭐" * int(machine.stars)
        stats_info.add_row("Rating:", f"{stars_display} ({machine.stars:.1f})")

    if machine.ratings_difficulty is not None:
        stats_info.add_row("Difficulty Rating:", f"{machine.ratings_difficulty:.1f}/10")

    console.print(Panel(stats_info, title="[bold]Statistics[/bold]", border_style="cyan"))

    # Your Progress (if authenticated)
    if hasattr(machine, "authUserInUserOwns") and (
        machine.authUserInUserOwns or machine.authUserInRootOwns
    ):
        progress_info = Table.grid(padding=(0, 2))
        progress_info.add_column(style="cyan", justify="right")
        progress_info.add_column()

        if machine.authUserInUserOwns:
            progress_info.add_row("User Flag:", "[green]✓ Owned[/green]")
        else:
            progress_info.add_row("User Flag:", "[dim]Not owned[/dim]")

        if machine.authUserInRootOwns:
            progress_info.add_row("Root Flag:", "[green]✓ Owned[/green]")
        else:
            progress_info.add_row("Root Flag:", "[dim]Not owned[/dim]")

        if hasattr(machine, "authUserHasReviewed") and machine.authUserHasReviewed:
            progress_info.add_row("Review:", "[green]✓ Reviewed[/green]")

        console.print(
            Panel(progress_info, title="[bold]Your Progress[/bold]", border_style="green")
        )

    # Recent Activity (last 20 submissions in order)
    if recent_activity and len(recent_activity) > 0:
        activity_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        activity_table.add_column("User")
        activity_table.add_column("Flag")
        activity_table.add_column("Time", style="magenta")

        # Show last 20 entries in order (API returns most recent first)
        for activity in recent_activity[:20]:
            activity_type = activity.get("type", "").lower()
            blood_type = (
                activity.get("blood_type", "").lower() if activity.get("blood_type") else ""
            )
            username = activity.get("user_name", activity.get("name", "Unknown"))
            date_diff = activity.get("date_diff", "")
            is_blood = activity_type == "blood"

            # Determine flag type and username style - for bloods, use blood_type field
            is_root = activity_type in ("root", "system") or blood_type == "root"
            if is_blood:
                if blood_type == "user":
                    flag_display = "[red]🩸[/red] [yellow]User[/yellow]"
                    username_display = f"[yellow]{username}[/yellow]"
                elif blood_type == "root":
                    flag_display = "[red bold]🩸 Root[/red bold]"
                    username_display = f"[red bold]{username}[/red bold]"
                else:
                    flag_display = "[red]🩸 Blood[/red]"
                    username_display = f"[red]{username}[/red]"
            elif activity_type == "user":
                flag_display = "[yellow]User[/yellow]"
                username_display = f"[yellow]{username}[/yellow]"
            elif is_root:
                flag_display = "[red bold]Root[/red bold]"
                username_display = f"[red bold]{username}[/red bold]"
            else:
                flag_display = activity_type
                username_display = username

            # Style time to match flag color
            if is_root:
                time_display = f"[red bold]{date_diff}[/red bold]"
            elif activity_type == "user" or blood_type == "user":
                time_display = f"[yellow]{date_diff}[/yellow]"
            else:
                time_display = date_diff

            activity_table.add_row(username_display, flag_display, time_display)

        console.print(
            Panel(activity_table, title="[bold]Recent Activity[/bold]", border_style="cyan")
        )

    console.print()


def print_user_info(user: Any) -> None:
    """
    Print user information in formatted panels.

    Args:
        user: User object
    """
    from rich.panel import Panel
    from rich.table import Table

    # Main header
    console.print(f"\n[bold cyan]═══ {user.name} ═══[/bold cyan]\n")

    # Basic Information Panel
    basic_info = Table.grid(padding=(0, 2))
    basic_info.add_column(style="cyan", justify="right")
    basic_info.add_column()

    basic_info.add_row("ID:", str(user.id))
    basic_info.add_row("Username:", f"[bold]{user.name}[/bold]")

    if user.rank:
        basic_info.add_row("Rank:", f"[cyan]{user.rank}[/cyan]")

    # Subscription type
    subscription_type = "Free"
    if hasattr(user, "isDedicatedVip") and user.isDedicatedVip:
        subscription_type = "[green]VIP+[/green]"
    elif hasattr(user, "isVip") and user.isVip:
        subscription_type = "[green]VIP[/green]"

    basic_info.add_row("Subscription:", subscription_type)

    if user.country_name:
        basic_info.add_row("Country:", user.country_name)

    console.print(Panel(basic_info, title="[bold]Basic Information[/bold]", border_style="cyan"))

    # Statistics Panel
    stats_info = Table.grid(padding=(0, 2))
    stats_info.add_column(style="cyan", justify="right")
    stats_info.add_column()

    stats_info.add_row("Points:", f"[yellow]{user.points}[/yellow]")
    stats_info.add_row("User Owns:", f"[green]{user.user_owns}[/green]")
    stats_info.add_row("System Owns:", f"[red]{user.system_owns}[/red]")

    if user.respects > 0:
        stats_info.add_row("Respects:", str(user.respects))

    console.print(Panel(stats_info, title="[bold]Statistics[/bold]", border_style="cyan"))

    # Blood Counts Panel (only if user has bloods)
    if (
        hasattr(user, "user_bloods")
        or hasattr(user, "system_bloods")
        or hasattr(user, "challenge_bloods")
    ):
        total_bloods = (
            getattr(user, "user_bloods", 0)
            + getattr(user, "system_bloods", 0)
            + getattr(user, "challenge_bloods", 0)
        )

        if total_bloods > 0:
            blood_info = Table.grid(padding=(0, 2))
            blood_info.add_column(style="cyan", justify="right")
            blood_info.add_column()

            if getattr(user, "user_bloods", 0) > 0:
                blood_info.add_row("User Bloods:", f"[red]{user.user_bloods}[/red]")
            if getattr(user, "system_bloods", 0) > 0:
                blood_info.add_row("System Bloods:", f"[red]{user.system_bloods}[/red]")
            if getattr(user, "challenge_bloods", 0) > 0:
                blood_info.add_row("Challenge Bloods:", f"[red]{user.challenge_bloods}[/red]")

            blood_info.add_row("Total Bloods:", f"[red bold]{total_bloods}[/red bold]")

            console.print(
                Panel(blood_info, title="[bold red]First Bloods[/bold red]", border_style="red")
            )

    # Team/Community Panel
    if user.team or user.university_name:
        community_info = Table.grid(padding=(0, 2))
        community_info.add_column(style="cyan", justify="right")
        community_info.add_column()

        if user.team:
            team_name = user.team.get("name", "Unknown")
            community_info.add_row("Team:", team_name)

            # Add team ranking if available
            if isinstance(user.team, dict) and "ranking" in user.team:
                community_info.add_row("Team Ranking:", f"#{user.team['ranking']}")

        if user.university_name:
            community_info.add_row("University:", user.university_name)

        console.print(Panel(community_info, title="[bold]Community[/bold]", border_style="cyan"))

    console.print()


def print_user_content(content: Any) -> None:
    """
    Print user created content (machines, challenges, etc).

    Args:
        content: UserContent object
    """
    from rich.panel import Panel

    # Created Machines
    if content.machines:
        machines_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        machines_table.add_column("Name", style="bold")
        machines_table.add_column("OS", style="blue")
        machines_table.add_column("Difficulty")
        machines_table.add_column("Rating", justify="right")
        machines_table.add_column("User Owns", justify="right", style="green")
        machines_table.add_column("Root Owns", justify="right", style="red")

        for machine in content.machines:
            difficulty_color = get_difficulty_color(machine.difficulty)
            machines_table.add_row(
                machine.name,
                machine.os or "-",
                Text(machine.difficulty or "-", style=difficulty_color),
                f"{machine.rating:.1f}" if machine.rating else "-",
                str(machine.user_owns),
                str(machine.system_owns),
            )

        console.print(
            Panel(
                machines_table,
                title=f"[bold]Created Machines ({len(content.machines)})[/bold]",
                border_style="cyan",
            )
        )

    # Created Challenges
    if content.challenges:
        challenges_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        challenges_table.add_column("Name", style="bold")
        challenges_table.add_column("Category", style="blue")
        challenges_table.add_column("Difficulty")
        challenges_table.add_column("Rating", justify="right")
        challenges_table.add_column("Solves", justify="right", style="green")

        for challenge in content.challenges:
            difficulty_color = get_difficulty_color(challenge.difficulty)
            challenges_table.add_row(
                challenge.name,
                challenge.category or "-",
                Text(challenge.difficulty or "-", style=difficulty_color),
                f"{challenge.rating:.1f}" if challenge.rating else "-",
                str(challenge.solves),
            )

        console.print(
            Panel(
                challenges_table,
                title=f"[bold]Created Challenges ({len(content.challenges)})[/bold]",
                border_style="cyan",
            )
        )

    # Created Sherlocks
    if content.sherlocks:
        sherlocks_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        sherlocks_table.add_column("Name", style="bold")
        sherlocks_table.add_column("Difficulty")
        sherlocks_table.add_column("Rating", justify="right")

        for sherlock in content.sherlocks:
            difficulty_color = get_difficulty_color(sherlock.difficulty)
            sherlocks_table.add_row(
                sherlock.name,
                Text(sherlock.difficulty or "-", style=difficulty_color),
                f"{sherlock.rating:.1f}" if sherlock.rating else "-",
            )

        console.print(
            Panel(
                sherlocks_table,
                title=f"[bold]Created Sherlocks ({len(content.sherlocks)})[/bold]",
                border_style="cyan",
            )
        )

    console.print()


def print_instance_table(instances: list[Any]) -> None:
    """
    Print active instances in a formatted table.

    Args:
        instances: List of MachineInstance objects
    """
    table = Table(title="Active Instances")

    table.add_column("Machine", style="bold")
    table.add_column("IP", style="yellow")
    table.add_column("Spawned", style="cyan")
    table.add_column("Expires", style="red")

    for instance in instances:
        spawned = (
            format_datetime_local(instance.spawned_at, "%Y-%m-%d %H:%M %Z")
            if instance.spawned_at
            else "-"
        )
        expires = (
            format_datetime_local(instance.expires_at, "%Y-%m-%d %H:%M %Z")
            if instance.expires_at
            else "-"
        )

        table.add_row(
            instance.machine_name,
            instance.ip,
            spawned,
            expires,
        )

    console.print(table)


def print_hosts_table(entries: list[tuple[str, str]]) -> None:
    """
    Print hosts entries in a formatted table.

    Args:
        entries: List of (ip, hostname) tuples
    """
    table = Table(title="HTB Hosts Entries")

    table.add_column("IP Address", style="yellow")
    table.add_column("Hostname", style="cyan")

    for ip, hostname in entries:
        table.add_row(ip, hostname)

    console.print(table)


def print_success(message: str) -> None:
    """Print success message."""
    console.print(f"[green]✓[/green] {message}")


def print_error(message: str) -> None:
    """Print error message."""
    console.print(f"[red]✗[/red] {message}", style="red")


def print_warning(message: str) -> None:
    """Print warning message."""
    console.print(f"[yellow]⚠[/yellow] {message}", style="yellow")


def print_info(message: str) -> None:
    """Print info message."""
    console.print(f"[blue]ℹ[/blue] {message}")


def print_team_info(team: Any) -> None:
    """
    Print team information in formatted panels.

    Args:
        team: Team object
    """
    from rich.panel import Panel
    from rich.table import Table

    # Main header
    console.print(f"\n[bold cyan]═══ {team.name} ═══[/bold cyan]\n")

    # Basic Information Panel
    basic_info = Table.grid(padding=(0, 2))
    basic_info.add_column(style="cyan", justify="right")
    basic_info.add_column()

    basic_info.add_row("ID:", str(team.id))
    basic_info.add_row("Name:", f"[bold]{team.name}[/bold]")

    if team.ranking:
        basic_info.add_row("Ranking:", f"[yellow]#{team.ranking}[/yellow]")

    if team.country_name:
        basic_info.add_row("Country:", team.country_name)

    visibility = "[green]Public[/green]" if team.public else "[dim]Private[/dim]"
    basic_info.add_row("Visibility:", visibility)

    basic_info.add_row("Members:", str(team.member_count))

    console.print(Panel(basic_info, title="[bold]Basic Information[/bold]", border_style="cyan"))

    # Description Panel
    if team.description:
        console.print(
            Panel(team.description, title="[bold]Description[/bold]", border_style="cyan")
        )

    # Statistics Panel
    stats_info = Table.grid(padding=(0, 2))
    stats_info.add_column(style="cyan", justify="right")
    stats_info.add_column()

    stats_info.add_row("Points:", f"[yellow]{team.points}[/yellow]")
    stats_info.add_row("User Owns:", f"[green]{team.user_owns}[/green]")
    stats_info.add_row("System Owns:", f"[red]{team.system_owns}[/red]")

    if team.respects > 0:
        stats_info.add_row("Respects:", str(team.respects))

    console.print(Panel(stats_info, title="[bold]Statistics[/bold]", border_style="cyan"))

    # Blood Counts Panel (only if team has bloods)
    total_bloods = team.user_bloods + team.system_bloods + team.challenge_bloods

    if total_bloods > 0:
        blood_info = Table.grid(padding=(0, 2))
        blood_info.add_column(style="cyan", justify="right")
        blood_info.add_column()

        if team.user_bloods > 0:
            blood_info.add_row("User Bloods:", f"[red]{team.user_bloods}[/red]")
        if team.system_bloods > 0:
            blood_info.add_row("System Bloods:", f"[red]{team.system_bloods}[/red]")
        if team.challenge_bloods > 0:
            blood_info.add_row("Challenge Bloods:", f"[red]{team.challenge_bloods}[/red]")

        blood_info.add_row("Total Bloods:", f"[red bold]{total_bloods}[/red bold]")

        console.print(
            Panel(blood_info, title="[bold red]First Bloods[/bold red]", border_style="red")
        )

    # Members Panel (if available)
    if team.members and len(team.members) > 0:
        members_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        members_table.add_column("Name", style="bold")
        members_table.add_column("Rank", style="cyan")
        members_table.add_column("Points", justify="right", style="yellow")
        members_table.add_column("User Owns", justify="right", style="green")
        members_table.add_column("System Owns", justify="right", style="red")
        members_table.add_column("Bloods", justify="right", style="red bold")

        # Sort members by points (highest first)
        sorted_members = sorted(team.members, key=lambda m: m.points, reverse=True)

        for member in sorted_members:
            # Mark captain if we know who it is
            name_display = member.name
            if team.captain_id and member.id == team.captain_id:
                name_display = f"👑 {member.name}"

            # Calculate total bloods for this member
            total_bloods = member.user_bloods_count + member.root_bloods_count

            # Format bloods display
            if total_bloods > 0:
                bloods_display = f"🩸 {total_bloods}"
            else:
                bloods_display = "-"

            members_table.add_row(
                name_display,
                member.rank or "-",
                str(member.points),
                str(member.user_owns),
                str(member.system_owns),
                bloods_display,
            )

        console.print(Panel(members_table, title="[bold]Team Members[/bold]", border_style="cyan"))

    console.print()


def get_prolab_difficulty_color(difficulty: str | None) -> str:
    """
    Get color for prolab difficulty/skill level.

    Args:
        difficulty: Skill level string

    Returns:
        Color name
    """
    if difficulty is None:
        return "white"

    difficulty_lower = difficulty.lower()
    if difficulty_lower in ("beginner", "easy"):
        return "green"
    elif difficulty_lower in ("intermediate", "medium"):
        return "yellow"
    elif difficulty_lower in ("advanced", "hard"):
        return "red"
    elif difficulty_lower in ("expert", "guru", "insane"):
        return "magenta"
    else:
        return "white"


def print_prolab_table(prolabs: list[Any]) -> None:
    """
    Print prolabs in a formatted table.

    Args:
        prolabs: List of ProLab objects
    """
    table = Table(title="ProLabs")

    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Skill Level", no_wrap=True)
    table.add_column("Machines", justify="right")
    table.add_column("Flags", justify="right")
    table.add_column("Progress", justify="right")
    table.add_column("Status", style="green")

    for prolab in prolabs:
        difficulty_color = get_prolab_difficulty_color(prolab.skill_level)
        difficulty_text = Text(prolab.skill_level or "Unknown", style=difficulty_color)

        status = "Active" if prolab.is_active else "Retired"
        status_color = "green" if prolab.is_active else "dim"

        # Format progress
        progress_pct = prolab.ownership if prolab.ownership else 0
        if progress_pct > 0:
            progress_str = f"{progress_pct:.1f}%"
        else:
            progress_str = "-"

        table.add_row(
            str(prolab.id),
            prolab.name,
            difficulty_text,
            str(prolab.machines_count),
            str(prolab.flags_count),
            progress_str,
            Text(status, style=status_color),
        )

    console.print(table)


def print_prolab_info(prolab: Any, debug: bool = False) -> None:
    """
    Print detailed prolab information.

    Args:
        prolab: ProLab object
        debug: Show debug information
    """
    from rich.panel import Panel
    from rich.progress_bar import ProgressBar
    from rich.table import Table

    difficulty_color = get_prolab_difficulty_color(prolab.skill_level)

    # Main header
    console.print(f"\n[bold cyan]═══ {prolab.name} ═══[/bold cyan]\n")

    # Basic Information Panel
    basic_info = Table.grid(padding=(0, 2))
    basic_info.add_column(style="cyan", justify="right")
    basic_info.add_column()

    basic_info.add_row("ID:", str(prolab.id))
    basic_info.add_row("Name:", f"[bold]{prolab.name}[/bold]")

    if prolab.identifier:
        basic_info.add_row("Identifier:", prolab.identifier)

    basic_info.add_row(
        "Skill Level:", Text(prolab.skill_level or "Unknown", style=difficulty_color)
    )

    if prolab.designated_category:
        basic_info.add_row("Category:", prolab.designated_category)

    basic_info.add_row(
        "Status:", "[green]Active[/green]" if prolab.is_active else "[dim]Retired[/dim]"
    )

    if prolab.mini:
        basic_info.add_row("Type:", "[yellow]Mini ProLab[/yellow]")

    if prolab.version:
        basic_info.add_row("Version:", prolab.version)

    if prolab.active_users:
        basic_info.add_row("Active Users:", str(prolab.active_users))

    console.print(Panel(basic_info, title="[bold]Basic Information[/bold]", border_style="cyan"))

    # Description Panel
    if prolab.description:
        description_text = html_to_plain_text(prolab.description)
        console.print(
            Panel(description_text, title="[bold]Description[/bold]", border_style="cyan")
        )

    # Statistics Panel
    stats_info = Table.grid(padding=(0, 2))
    stats_info.add_column(style="cyan", justify="right")
    stats_info.add_column()

    stats_info.add_row("Machines:", f"[blue]{prolab.machines_count}[/blue]")
    stats_info.add_row("Flags:", f"[yellow]{prolab.flags_count}[/yellow]")

    if prolab.lab_servers_count:
        stats_info.add_row("Lab Servers:", str(prolab.lab_servers_count))

    console.print(Panel(stats_info, title="[bold]Statistics[/bold]", border_style="cyan"))

    # Progress Panel
    if prolab.progress or prolab.ownership > 0:
        progress_info = Table.grid(padding=(0, 2))
        progress_info.add_column(style="cyan", justify="right")
        progress_info.add_column()

        ownership = prolab.ownership
        if prolab.progress:
            ownership = prolab.progress.ownership

        progress_bar = ProgressBar(total=100, completed=ownership, width=40)

        progress_info.add_row("Completion:", progress_bar)
        progress_info.add_row("", f"{ownership:.1f}%")

        if prolab.flags_owned > 0 or prolab.total_flags > 0:
            progress_info.add_row(
                "Flags Owned:", f"[green]{prolab.flags_owned}[/green] / {prolab.total_flags}"
            )

        # Certificate eligibility
        if prolab.user_eligible_for_certificate:
            progress_info.add_row("Certificate:", "[green]Eligible[/green]")
        elif prolab.progress and prolab.progress.ownership_required_for_certification:
            required = prolab.progress.ownership_required_for_certification
            progress_info.add_row("Cert Requires:", f"{required}% completion")

        console.print(
            Panel(progress_info, title="[bold]Your Progress[/bold]", border_style="green")
        )

    # Milestones Panel
    if prolab.progress and prolab.progress.milestones:
        milestone_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        milestone_table.add_column("Progress", style="cyan", justify="right")
        milestone_table.add_column("Milestone", style="bold")
        milestone_table.add_column("Status", justify="center")

        for milestone in prolab.progress.milestones:
            status = (
                "[green]Reached[/green]" if milestone.is_milestone_reached else "[dim]Locked[/dim]"
            )
            milestone_table.add_row(
                f"{milestone.percent:.0f}%",
                milestone.text or milestone.description or "-",
                status,
            )

        console.print(Panel(milestone_table, title="[bold]Milestones[/bold]", border_style="cyan"))

    # Links Panel
    links_info = []
    if prolab.discord_url:
        links_info.append(f"Discord: {prolab.discord_url}")
    if prolab.forum:
        links_info.append(f"Forum: {prolab.forum}")
    if prolab.writeup_link:
        links_info.append(f"Writeup: {prolab.writeup_link}")

    if links_info:
        console.print(Panel("\n".join(links_info), title="[bold]Links[/bold]", border_style="cyan"))

    # Entry Points Panel
    if prolab.entry_points:
        if isinstance(prolab.entry_points, list):
            entry_points_str = "\n".join(str(e) for e in prolab.entry_points)
        else:
            entry_points_str = str(prolab.entry_points)
        console.print(
            Panel(entry_points_str, title="[bold]Entry Points[/bold]", border_style="yellow")
        )

    console.print()


def print_prolab_progress(
    prolab: Any, progress: Any, flags: list[Any], debug: bool = False
) -> None:
    """
    Print detailed prolab progress with flag breakdown.

    Args:
        prolab: ProLab object
        progress: ProLabProgress object
        flags: List of ProLabFlag objects
        debug: Show debug information
    """
    from rich.panel import Panel
    from rich.progress_bar import ProgressBar
    from rich.table import Table

    # Main header
    console.print(f"\n[bold cyan]═══ {prolab.name} - Progress ═══[/bold cyan]\n")

    # Overall Progress Panel
    progress_info = Table.grid(padding=(0, 2))
    progress_info.add_column(style="cyan", justify="right")
    progress_info.add_column()

    ownership = progress.ownership if progress else 0

    # Progress bar
    progress_bar = ProgressBar(total=100, completed=ownership, width=40)
    progress_info.add_row("Completion:", progress_bar)
    progress_info.add_row("", f"{ownership:.1f}%")

    # Flag counts
    owned_flags = sum(1 for f in flags if f.owned)
    total_flags = len(flags)
    progress_info.add_row("Flags:", f"[green]{owned_flags}[/green] / {total_flags}")

    # Points
    owned_points = sum(f.points for f in flags if f.owned)
    total_points = sum(f.points for f in flags)
    progress_info.add_row("Points:", f"[yellow]{owned_points}[/yellow] / {total_points}")

    # Certificate eligibility
    if progress and progress.ownership_required_for_certification:
        required = progress.ownership_required_for_certification
        if ownership >= required:
            progress_info.add_row("Certificate:", "[green]Eligible[/green]")
        else:
            remaining = required - ownership
            progress_info.add_row("Certificate:", f"[yellow]{remaining:.1f}% more needed[/yellow]")

    console.print(Panel(progress_info, title="[bold]Overall Progress[/bold]", border_style="green"))

    # Milestones Panel
    if progress and progress.milestones:
        milestone_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        milestone_table.add_column("Progress", style="cyan", justify="right")
        milestone_table.add_column("Milestone", style="bold")
        milestone_table.add_column("Rarity", style="magenta")
        milestone_table.add_column("Status", justify="center")

        for milestone in progress.milestones:
            status = (
                "[green]Reached[/green]" if milestone.is_milestone_reached else "[dim]Locked[/dim]"
            )
            rarity = milestone.rarity or "-"
            milestone_table.add_row(
                f"{milestone.percent:.0f}%",
                milestone.text or milestone.description or "-",
                rarity,
                status,
            )

        console.print(Panel(milestone_table, title="[bold]Milestones[/bold]", border_style="cyan"))

    # Flags Table
    if flags:
        flags_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        flags_table.add_column("ID", style="dim", justify="right")
        flags_table.add_column("Flag", style="bold")
        flags_table.add_column("Points", justify="right", style="yellow")
        flags_table.add_column("Status", justify="center")

        # Sort flags: owned first, then by ID
        sorted_flags = sorted(flags, key=lambda f: (not f.owned, f.id))

        for flag in sorted_flags:
            if flag.owned:
                status = "[green]Owned[/green]"
                name_style = "green"
            else:
                status = "[dim]Not Owned[/dim]"
                name_style = "white"

            flags_table.add_row(
                str(flag.id),
                Text(flag.title, style=name_style),
                str(flag.points),
                status,
            )

        console.print(Panel(flags_table, title="[bold]Flags[/bold]", border_style="cyan"))

    console.print()


def print_challenge_table(challenges: list[Any]) -> None:
    """
    Print challenges in a formatted table.

    Args:
        challenges: List of Challenge objects
    """
    table = Table(title="Challenges")

    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Category", style="blue")
    table.add_column("Difficulty", no_wrap=True)
    table.add_column("Points", justify="right")
    table.add_column("Solves", justify="right")
    table.add_column("Status", style="green")

    for challenge in challenges:
        difficulty_color = get_difficulty_color(challenge.difficulty)
        difficulty_text = Text(challenge.difficulty or "Unknown", style=difficulty_color)

        if challenge.solved:
            status = Text("Solved", style="green")
        elif challenge.retired:
            status = Text("Retired", style="dim")
        else:
            status = Text("Active", style="yellow")

        table.add_row(
            str(challenge.id),
            challenge.name,
            challenge.category or "-",
            difficulty_text,
            str(challenge.points),
            str(challenge.solves),
            status,
        )

    console.print(table)


def print_challenge_info(challenge: Any) -> None:
    """
    Print detailed challenge information.

    Args:
        challenge: Challenge object
    """
    from rich.panel import Panel

    difficulty_color = get_difficulty_color(challenge.difficulty)

    # Header
    console.print(f"\n[bold cyan]Challenge: {challenge.name}[/bold cyan]")
    console.print()

    # Basic Info Panel
    info = Table.grid(padding=(0, 2))
    info.add_column(style="cyan", justify="right")
    info.add_column()

    info.add_row("ID:", str(challenge.id))
    info.add_row("Category:", challenge.category or "-")
    info.add_row("Difficulty:", Text(challenge.difficulty or "Unknown", style=difficulty_color))
    info.add_row("Points:", str(challenge.points))
    info.add_row("Solves:", str(challenge.solves))

    # Status
    if challenge.solved:
        status = "[green]Solved[/green]"
    elif challenge.retired:
        status = "[dim]Retired[/dim]"
    else:
        status = "[yellow]Active[/yellow]"
    info.add_row("Status:", status)

    # Features
    features = []
    if challenge.has_docker:
        features.append("[cyan]Docker Instance[/cyan]")
    if challenge.has_download:
        features.append("[cyan]Downloadable[/cyan]")
    if features:
        info.add_row("Features:", " | ".join(features))

    # Authors
    authors = []
    if challenge.creator_name:
        authors.append(challenge.creator_name)
    if challenge.creator2_name:
        authors.append(challenge.creator2_name)
    if authors:
        info.add_row("Author(s):", ", ".join(authors))

    # First blood
    if challenge.first_blood_user:
        blood_text = challenge.first_blood_user
        if challenge.first_blood_time:
            blood_text += f" ({challenge.first_blood_time})"
        info.add_row("First Blood:", f"[red]{blood_text}[/red]")

    # Release date
    if challenge.release_date:
        release_str = format_datetime_local(challenge.release_date, "%Y-%m-%d %H:%M %Z")
        info.add_row("Released:", release_str)

    console.print(Panel(info, title="[bold]Challenge Info[/bold]", border_style="cyan"))

    # Description Panel
    if challenge.description:
        description = html_to_plain_text(challenge.description)
        console.print(Panel(description, title="[bold]Description[/bold]", border_style="cyan"))

    # Active instance info
    if challenge.docker_ip:
        instance_info = Table.grid(padding=(0, 2))
        instance_info.add_column(style="green", justify="right")
        instance_info.add_column()
        instance_info.add_row("IP:", challenge.docker_ip)
        if challenge.docker_ports:
            instance_info.add_row("Port(s):", str(challenge.docker_ports))
        console.print(
            Panel(
                instance_info,
                title="[bold green]Active Instance[/bold green]",
                border_style="green",
            )
        )

    console.print()


def print_sherlock_table(sherlocks: list[Any]) -> None:
    """
    Print sherlocks in a formatted table.

    Args:
        sherlocks: List of Sherlock objects
    """
    table = Table(title="Sherlocks")

    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Category", style="blue")
    table.add_column("Difficulty", no_wrap=True)
    table.add_column("Solves", justify="right")
    table.add_column("Progress", justify="right")
    table.add_column("Status")

    for sherlock in sherlocks:
        difficulty_color = get_difficulty_color(sherlock.difficulty)
        difficulty_text = Text(
            sherlock.difficulty or "Unknown",
            style=difficulty_color,
        )

        # Progress display
        if sherlock.progress and sherlock.progress > 0:
            progress_str = f"{sherlock.progress:.0f}%"
        else:
            progress_str = "-"

        # Status
        if sherlock.is_owned:
            status = Text("Owned", style="green")
        elif sherlock.is_active:
            status = Text("Active", style="yellow")
        else:
            status = Text("Retired", style="dim")

        table.add_row(
            str(sherlock.id),
            sherlock.name,
            sherlock.category_name or "-",
            difficulty_text,
            str(sherlock.solves),
            progress_str,
            status,
        )

    console.print(table)


def print_sherlock_info(sherlock: Any, tasks: list[Any] | None = None) -> None:
    """
    Print detailed sherlock information with task list.

    Args:
        sherlock: Sherlock object
        tasks: List of SherlockTask objects
    """
    from rich.panel import Panel

    difficulty_color = get_difficulty_color(sherlock.difficulty)

    # Header
    console.print(f"\n[bold cyan]═══ {sherlock.name} ═══[/bold cyan]\n")

    # Basic Info Panel
    info = Table.grid(padding=(0, 2))
    info.add_column(style="cyan", justify="right")
    info.add_column()

    info.add_row("ID:", str(sherlock.id))
    info.add_row("Name:", f"[bold]{sherlock.name}[/bold]")
    info.add_row("Category:", sherlock.category_name or "-")
    info.add_row(
        "Difficulty:",
        Text(sherlock.difficulty or "Unknown", style=difficulty_color),
    )
    info.add_row("Solves:", str(sherlock.solves))

    # Status
    if sherlock.is_owned:
        status = "[green]Owned[/green]"
    elif sherlock.is_active:
        status = "[yellow]Active[/yellow]"
    else:
        status = "[dim]Retired[/dim]"
    info.add_row("Status:", status)

    # Progress
    if sherlock.progress and sherlock.progress > 0:
        info.add_row("Progress:", f"{sherlock.progress:.0f}%")

    if sherlock.rating is not None:
        info.add_row("Rating:", f"{sherlock.rating:.1f}")

    if sherlock.release_date:
        release_str = format_datetime_local(sherlock.release_date, "%Y-%m-%d %H:%M %Z")
        info.add_row("Released:", release_str)

    console.print(Panel(info, title="[bold]Sherlock Info[/bold]", border_style="cyan"))

    # Description Panel
    if sherlock.description:
        description = html_to_plain_text(sherlock.description)
        console.print(Panel(description, title="[bold]Description[/bold]", border_style="cyan"))

    # Tasks Panel
    if tasks:
        tasks_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        tasks_table.add_column("ID", style="dim", justify="right")
        tasks_table.add_column("Question", style="bold")
        tasks_table.add_column("Format", style="dim")
        tasks_table.add_column("Status", justify="center")

        completed_count = 0
        for task in tasks:
            if task.completed:
                completed_count += 1
                task_status = "[green]Completed[/green]"
                name_style = "green"
            else:
                task_status = "[dim]Pending[/dim]"
                name_style = "white"

            tasks_table.add_row(
                str(task.id),
                Text(task.title, style=name_style),
                task.masked_flag or "-",
                task_status,
            )

        title = f"[bold]Tasks ({completed_count}/{len(tasks)} completed)[/bold]"
        console.print(Panel(tasks_table, title=title, border_style="cyan"))

    console.print()


def print_vpn_servers_table(
    servers: list[Any],
    assigned_id: int | None = None,
    title: str = "VPN Servers",
) -> None:
    """
    Print a table of VPN servers.

    Args:
        servers: List of VPNServer objects
        assigned_id: ID of the currently assigned server (highlighted)
        title: Table title
    """
    table = Table(title=title, show_header=True, header_style="bold cyan")
    table.add_column("ID", style="dim", width=6)
    table.add_column("Name", style="white")
    table.add_column("Location", style="cyan", width=8)
    table.add_column("Clients", justify="right", width=8)
    table.add_column("Status", width=12)

    for server in sorted(servers, key=lambda s: (s.location, s.friendly_name)):
        is_assigned = server.id == assigned_id
        status = "[green]● assigned[/green]" if is_assigned else "[dim]○ available[/dim]"
        name_style = "bold green" if is_assigned else "white"
        table.add_row(
            str(server.id),
            Text(server.friendly_name, style=name_style),
            server.location or "-",
            str(server.current_clients),
            status,
        )

    console.print(table)


def print_vpn_overview(connections: dict[str, Any]) -> None:
    """
    Print an overview of all current VPN connections.

    Args:
        connections: Data from /connections endpoint
    """
    table = Table(title="VPN Connections Overview", show_header=True, header_style="bold cyan")
    table.add_column("Product", style="white")
    table.add_column("Server", style="cyan")
    table.add_column("Location", width=8)
    table.add_column("Clients", justify="right", width=8)

    def _add_row(product: str, data: dict) -> None:
        assigned = data.get("assigned_server")
        if assigned:
            table.add_row(
                product,
                assigned.get("friendly_name", "-"),
                assigned.get("location", "-"),
                str(assigned.get("current_clients", "-")),
            )
        else:
            table.add_row(product, "[dim]none[/dim]", "-", "-")

    # Standard products
    for key, label in [
        ("lab", "Labs"),
        ("starting_point", "Starting Point"),
        ("fortresses", "Fortresses"),
        ("release_arena", "Release Arena"),
        ("endgames", "Endgames"),
    ]:
        if key in connections:
            _add_row(label, connections[key])

    # Pro Labs
    pro_labs = connections.get("pro_labs", {})
    for key, data in pro_labs.items():
        if not isinstance(data, dict) or "pro_lab" not in data:
            continue
        lab_name = data["pro_lab"].get("name", key)
        _add_row(f"ProLab: {lab_name}", data)

    console.print(table)
