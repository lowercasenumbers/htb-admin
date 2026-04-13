"""VPN management commands."""

import os
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from htb_admin.api.client import HTBAPIError, HTBAuthenticationError, HTBClient
from htb_admin.api.prolabs import ProLabAPI
from htb_admin.api.vpn import VPNAPI
from htb_admin.utils.formatters import (
    print_error,
    print_info,
    print_success,
    print_vpn_overview,
    print_vpn_servers_table,
    print_warning,
)

console = Console()
app = typer.Typer(
    help="VPN management commands",
    context_settings={"help_option_names": ["-h", "--help"]},
)

# Canonical product names accepted on the CLI
_LABS_ALIASES = {"labs", "lab", "machines"}
_RELEASE_ARENA_ALIASES = {"release-arena", "release_arena", "ra", "release"}

_PRODUCT_PREFIX = {
    "labs": "labs",
    "release_arena": "release_arena",
    "prolab": "pro_labs",
}


def _ovpn_filename(content: bytes, product_type: str, tcp: bool = False) -> str:
    """
    Derive the GUI-style filename from OVPN content.

    Parses the remote hostname (e.g. edge-us-dante-4.hackthebox.eu) and builds:
      pro_labs_us-dante-4.ovpn
      labs_us-dedivip-1.ovpn
      release_arena_us-release-2.ovpn

    Falls back to a generic name if the hostname cannot be parsed.
    """
    for line in content.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith("remote ") and not line.startswith("remote-"):
            parts = line.split()
            if len(parts) >= 2:
                hostname = parts[1]  # edge-us-dante-4.hackthebox.eu
                if hostname.startswith("edge-"):
                    slug = hostname.split(".")[0][len("edge-"):]  # us-dante-4
                    prefix = _PRODUCT_PREFIX.get(product_type, "vpn")
                    tcp_suffix = "-tcp" if tcp else ""
                    return f"{prefix}_{slug}{tcp_suffix}.ovpn"
    return f"vpn-download{'_tcp' if tcp else ''}.ovpn"


def _resolve_product(product: str) -> tuple[str, int | None]:
    """
    Resolve a user-supplied product string.

    Returns:
        (product_type, prolab_id)
        product_type is one of: "labs", "release_arena", "prolab"
        prolab_id is set only when product_type == "prolab"
    """
    lower = product.strip().lower()

    if lower in _LABS_ALIASES:
        return "labs", None

    if lower in _RELEASE_ARENA_ALIASES:
        return "release_arena", None

    # Treat as prolab name — look it up
    with HTBClient() as client:
        prolab_api = ProLabAPI(client)
        prolab = prolab_api.search_prolab(product)

    if not prolab:
        print_error(f"Unknown product or prolab: '{product}'")
        print_info("Valid products: labs, release-arena, or a prolab name (e.g. dante, shinra)")
        raise typer.Exit(1)

    return "prolab", prolab.id


@app.command("servers")
def list_servers(
    product: str | None = typer.Argument(
        None,
        help="Product to list servers for: labs, release-arena, or a prolab name. "
             "Omit to show a connection overview.",
    ),
) -> None:
    """List available VPN servers, or show a connection overview if no product given."""
    try:
        with HTBClient() as client:
            vpn_api = VPNAPI(client)

            if product is None:
                # Show overview of all connections
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Fetching VPN connections...", total=None)
                    overview = vpn_api.get_connections_overview()
                print_vpn_overview(overview)
                return

            product_type, prolab_id = _resolve_product(product)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(description="Fetching VPN servers...", total=None)

                if product_type == "labs":
                    assigned, servers = vpn_api.get_lab_servers()
                    title = "Labs VPN Servers"
                elif product_type == "release_arena":
                    assigned, servers = vpn_api.get_release_arena_servers()
                    title = "Release Arena VPN Servers"
                else:
                    assigned, servers = vpn_api.get_prolab_servers(prolab_id)
                    title = f"ProLab VPN Servers — {product.title()}"

            if not servers:
                print_warning("No servers found")
                raise typer.Exit(0)

            assigned_id = assigned.id if assigned else None
            print_vpn_servers_table(servers, assigned_id=assigned_id, title=title)

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to fetch servers: {str(e)}")
        raise typer.Exit(1)


@app.command("download")
def download(
    product: str | None = typer.Argument(
        None,
        help="Product to download VPN for: labs, release-arena, or a prolab name.",
    ),
    server_id: int | None = typer.Option(
        None, "--server", "-s", help="Server ID to download. Skips interactive selection."
    ),
    output: Path | None = typer.Option(
        None, "--out", "-o", help="Output file path (default: current directory)."
    ),
    tcp: bool = typer.Option(False, "--tcp", help="Download TCP variant instead of UDP."),
) -> None:
    """Download an OpenVPN configuration file.

    If no --server is given, available servers are listed and you are prompted
    to choose one. If no product is given, you are prompted for one.
    """
    try:
        with HTBClient() as client:
            vpn_api = VPNAPI(client)

            # Resolve product type (defer lookup until we have a product string)
            product_type = "prolab"  # sensible default for filename prefix
            prolab_id: int | None = None
            _product_resolved = False

            # ── Determine the server to download ─────────────────────────────
            if server_id is None:
                # Need to list servers and ask the user to pick
                if product is None:
                    product = typer.prompt(
                        "Product (labs / release-arena / prolab name)"
                    )

                product_type, prolab_id = _resolve_product(product)
                _product_resolved = True

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    progress.add_task(description="Fetching VPN servers...", total=None)

                    if product_type == "labs":
                        assigned, servers = vpn_api.get_lab_servers()
                        title = "Labs VPN Servers"
                    elif product_type == "release_arena":
                        assigned, servers = vpn_api.get_release_arena_servers()
                        title = "Release Arena VPN Servers"
                    else:
                        assigned, servers = vpn_api.get_prolab_servers(prolab_id)
                        title = f"ProLab VPN Servers — {product.title()}"


                if not servers:
                    print_warning("No servers found for this product")
                    raise typer.Exit(1)

                assigned_id = assigned.id if assigned else None
                print_vpn_servers_table(servers, assigned_id=assigned_id, title=title)

                server_id = typer.prompt("Enter server ID to download", type=int)

                # Validate the chosen ID
                valid_ids = {s.id for s in servers}
                if server_id not in valid_ids:
                    print_error(f"Server ID {server_id} is not in the listed servers")
                    raise typer.Exit(1)

            # Resolve product type for filename when --server was given directly
            if not _product_resolved and product is not None:
                product_type, _ = _resolve_product(product)

            # ── Switch + fetch content ────────────────────────────────────────
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task(
                    description=f"Switching to server {server_id} and downloading...",
                    total=None,
                )
                content = vpn_api.get_ovpn_content(server_id=server_id, tcp=tcp)

            # ── Resolve output path ───────────────────────────────────────────
            if output is None:
                filename = _ovpn_filename(content, product_type, tcp=tcp)
                output = Path(os.getcwd()) / filename
            else:
                output = Path(output)

            output.write_bytes(content)
            print_success(f"Saved: {output}")

    except HTBAuthenticationError:
        print_error("Authentication failed. Run 'htb-admin init' to configure your API token")
        raise typer.Exit(1)
    except HTBAPIError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to download VPN config: {str(e)}")
        raise typer.Exit(1)
