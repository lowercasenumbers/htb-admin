"""Output formatting utilities."""

import json
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import yaml
from rich.console import Console
from rich.table import Table
from rich.text import Text

from htb_admin.config import load_config

console = Console()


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


def format_datetime_local(dt: datetime | None, format_str: str = '%Y-%m-%d %H:%M:%S %Z') -> str:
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
        return dt.strftime(format_str.replace('%Z', 'UTC'))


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
        return None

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
    console.print(f"Difficulty: [{difficulty_color}]{format_difficulty_text(machine.difficulty)}[/{difficulty_color}]")
    console.print(f"Points: {machine.points}")
    console.print(f"Status: {'[green]Active[/green]' if machine.is_active else '[dim]Retired[/dim]'}")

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


def print_machine_detailed(machine: Any, debug: bool = False, recent_activity: list[dict] | None = None) -> None:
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
    basic_info.add_row("Difficulty:", Text(format_difficulty_text(machine.difficulty), style=difficulty_color))
    basic_info.add_row("Points:", str(machine.points))
    basic_info.add_row("Status:", "[green]Active[/green]" if machine.is_active else "[dim]Retired[/dim]")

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
                "[yellow]User Blood[/yellow]",
                f"[red bold]{username}[/red bold]",
                time_str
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
                "[red]Root Blood[/red]",
                f"[red bold]{username}[/red bold]",
                time_str
            )

        console.print(Panel(blood_table, title="[bold red]First Bloods 🩸[/bold red]", border_style="red"))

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
    if hasattr(machine, 'authUserInUserOwns') and (machine.authUserInUserOwns or machine.authUserInRootOwns):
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

        if hasattr(machine, 'authUserHasReviewed') and machine.authUserHasReviewed:
            progress_info.add_row("Review:", "[green]✓ Reviewed[/green]")

        console.print(Panel(progress_info, title="[bold]Your Progress[/bold]", border_style="green"))

    # Recent Activity (last 10 submissions)
    if recent_activity and len(recent_activity) > 0:
        activity_table = Table(show_header=True, header_style="bold cyan", border_style="cyan")
        activity_table.add_column("User", style="red bold")
        activity_table.add_column("Type", style="yellow")
        activity_table.add_column("Time", style="magenta")

        # Get last 10 entries, separate by type
        user_submissions = []
        root_submissions = []

        for activity in recent_activity:
            activity_type = activity.get("type", "").lower()
            username = activity.get("user_name", activity.get("name", "Unknown"))
            date_diff = activity.get("date_diff", "")

            if "user" in activity_type:
                user_submissions.append((username, date_diff))
            elif "root" in activity_type or "system" in activity_type:
                root_submissions.append((username, date_diff))

        # Add last 10 user flag submissions
        user_count = 0
        for username, date_diff in user_submissions[:10]:
            activity_table.add_row(
                f"[red bold]{username}[/red bold]",
                "[yellow]User Flag[/yellow]",
                date_diff
            )
            user_count += 1

        # Add last 10 root flag submissions
        root_count = 0
        for username, date_diff in root_submissions[:10]:
            activity_table.add_row(
                f"[red bold]{username}[/red bold]",
                "[red]Root Flag[/red]",
                date_diff
            )
            root_count += 1

        if user_count > 0 or root_count > 0:
            console.print(Panel(activity_table, title="[bold]Recent Submissions (Last 10)[/bold]", border_style="cyan"))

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
    if hasattr(user, 'isDedicatedVip') and user.isDedicatedVip:
        subscription_type = "[green]VIP+[/green]"
    elif hasattr(user, 'isVip') and user.isVip:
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
    if hasattr(user, 'user_bloods') or hasattr(user, 'system_bloods') or hasattr(user, 'challenge_bloods'):
        total_bloods = (getattr(user, 'user_bloods', 0) +
                       getattr(user, 'system_bloods', 0) +
                       getattr(user, 'challenge_bloods', 0))

        if total_bloods > 0:
            blood_info = Table.grid(padding=(0, 2))
            blood_info.add_column(style="cyan", justify="right")
            blood_info.add_column()

            if getattr(user, 'user_bloods', 0) > 0:
                blood_info.add_row("User Bloods:", f"[red]{user.user_bloods}[/red]")
            if getattr(user, 'system_bloods', 0) > 0:
                blood_info.add_row("System Bloods:", f"[red]{user.system_bloods}[/red]")
            if getattr(user, 'challenge_bloods', 0) > 0:
                blood_info.add_row("Challenge Bloods:", f"[red]{user.challenge_bloods}[/red]")

            blood_info.add_row("Total Bloods:", f"[red bold]{total_bloods}[/red bold]")

            console.print(Panel(blood_info, title="[bold red]First Bloods[/bold red]", border_style="red"))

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
        spawned = format_datetime_local(instance.spawned_at, "%Y-%m-%d %H:%M %Z") if instance.spawned_at else "-"
        expires = format_datetime_local(instance.expires_at, "%Y-%m-%d %H:%M %Z") if instance.expires_at else "-"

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
        console.print(Panel(team.description, title="[bold]Description[/bold]", border_style="cyan"))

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

        console.print(Panel(blood_info, title="[bold red]First Bloods[/bold red]", border_style="red"))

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
