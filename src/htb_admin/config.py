"""Configuration management for htb-admin."""

import os
from pathlib import Path
from typing import Any

import keyring
import yaml
from pydantic import BaseModel, ConfigDict, Field


class _ValidatedModel(BaseModel):
    """Base for config models that re-validates on attribute assignment.

    Without this, set_config_value() / direct setattr() can poison the
    config file with the wrong type — assigning a string to an int field
    would silently round-trip through yaml and surprise the user later.
    """

    model_config = ConfigDict(validate_assignment=True)


def _get_local_timezone() -> str:
    """Get the system's local IANA timezone name (e.g. 'America/New_York')."""
    # Check TZ environment variable
    tz = os.environ.get("TZ", "")
    if tz:
        return tz.lstrip(":")

    # Try /etc/timezone (Debian/Ubuntu)
    try:
        with open("/etc/timezone") as f:
            tz = f.read().strip()
            if tz:
                return tz
    except OSError:
        pass

    # Try resolving /etc/localtime symlink (most Linux/macOS)
    try:
        link = os.readlink("/etc/localtime")
        prefix = "zoneinfo/"
        if prefix in link:
            return link.split(prefix, 1)[1]
    except OSError:
        pass

    return "UTC"


class APIConfig(_ValidatedModel):
    """API configuration."""

    base_url: str = "https://labs.hackthebox.com/api/v4"
    timeout: int = 30


class HostsConfig(_ValidatedModel):
    """Hosts file configuration."""

    auto_update: bool = True
    backup_enabled: bool = True
    hosts_file: str = Field(default_factory=lambda: _get_default_hosts_file())


class HooksConfig(_ValidatedModel):
    """Hooks configuration."""

    enabled: bool = True
    post_spawn: str | None = None
    pre_stop: str | None = None
    post_submit: str | None = None
    timeout: int = 300


class AutomationConfig(_ValidatedModel):
    """Automation configuration."""

    create_project_dir: bool = True
    project_dir_template: str = "~/htb/machines/{machine_name}"
    project_subdirs: list[str] = ["recon", "exploit", "loot", "screenshots"]


class PreferencesConfig(_ValidatedModel):
    """User preferences."""

    output_format: str = "table"  # table, json, yaml
    timezone: str = Field(default_factory=_get_local_timezone)
    color_output: bool = True
    # Extra directories to search when resolving relative .ovpn paths.
    # Users keeping configs outside the defaults (cwd, $HOME, /etc/openvpn)
    # can list those directories here.
    vpn_search_paths: list[str] = Field(default_factory=list)


class CacheConfig(_ValidatedModel):
    """Cache configuration."""

    enabled: bool = True
    ttl: int = 300


class ActiveConfig(_ValidatedModel):
    """Active item tracking."""

    machine: str | None = None
    prolab: str | None = None


class Config(_ValidatedModel):
    """Main configuration model."""

    api: APIConfig = Field(default_factory=APIConfig)
    hosts: HostsConfig = Field(default_factory=HostsConfig)
    hooks: HooksConfig = Field(default_factory=HooksConfig)
    automation: AutomationConfig = Field(default_factory=AutomationConfig)
    preferences: PreferencesConfig = Field(default_factory=PreferencesConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    active: ActiveConfig = Field(default_factory=ActiveConfig)
    vhosts: dict[str, list[str]] = Field(default_factory=dict)


def _get_default_hosts_file() -> str:
    """Get the default hosts file path for the current platform."""
    if os.name == "nt":  # Windows
        return r"C:\Windows\System32\drivers\etc\hosts"
    else:  # Linux/Mac
        return "/etc/hosts"


def get_config_dir() -> Path:
    """Get the configuration directory path."""
    if os.name == "nt":  # Windows
        config_dir = Path(os.environ.get("APPDATA", "~")) / "htb-admin"
    else:  # Linux/Mac
        # When running under sudo, use the original user's home so that
        # the user's config (hooks, preferences, etc.) is found regardless
        # of whether sudo was invoked with -E or not.
        sudo_user = os.environ.get("SUDO_USER")
        if sudo_user and os.geteuid() == 0:
            try:
                import pwd

                user_home = Path(pwd.getpwnam(sudo_user).pw_dir)
            except (KeyError, ImportError):
                user_home = Path.home()
        else:
            user_home = Path.home()
        config_dir = user_home / ".config" / "htb-admin"

    config_dir = config_dir.expanduser()
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_file() -> Path:
    """Get the configuration file path."""
    return get_config_dir() / "config.yaml"


def load_config() -> Config:
    """Load configuration from file or create default."""
    config_file = get_config_file()

    if config_file.exists():
        with open(config_file) as f:
            data = yaml.safe_load(f) or {}
        return Config(**data)
    else:
        # Return default config
        return Config()


def save_config(config: Config) -> None:
    """Save configuration to file."""
    config_file = get_config_file()

    # Convert to dict and remove token (stored in keyring)
    data = config.model_dump()

    with open(config_file, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)

    # Set restrictive permissions on config file (user-only)
    if os.name != "nt":
        os.chmod(config_file, 0o600)


def get_api_token() -> str | None:
    """Get API token from keyring."""
    try:
        return keyring.get_password("htb-admin", "api_token")
    except Exception:
        return None


def set_api_token(token: str) -> None:
    """Store API token in keyring."""
    keyring.set_password("htb-admin", "api_token", token)


def delete_api_token() -> None:
    """Delete API token from keyring."""
    try:
        keyring.delete_password("htb-admin", "api_token")
    except Exception:
        pass


def get_config_value(key: str) -> Any:
    """Get a configuration value by dot-notation key (e.g., 'hosts.auto_update')."""
    config = load_config()
    keys = key.split(".")

    value: Any = config
    for k in keys:
        if isinstance(value, BaseModel):
            value = getattr(value, k, None)
        elif isinstance(value, dict):
            value = value.get(k)
        else:
            return None

    return value


def set_config_value(key: str, value: Any) -> None:
    """Set a configuration value by dot-notation key."""
    config = load_config()
    keys = key.split(".")

    # Navigate to the parent object
    obj: Any = config
    for k in keys[:-1]:
        if isinstance(obj, BaseModel):
            obj = getattr(obj, k)
        elif isinstance(obj, dict):
            obj = obj.get(k)
        else:
            raise ValueError(f"Invalid configuration key: {key}")

    # Set the value
    final_key = keys[-1]
    if isinstance(obj, BaseModel):
        setattr(obj, final_key, value)
    elif isinstance(obj, dict):
        obj[final_key] = value
    else:
        raise ValueError(f"Invalid configuration key: {key}")

    save_config(config)


def get_active_prolab() -> str | None:
    """Get the currently active prolab."""
    config = load_config()
    return config.active.prolab


def set_active_prolab(name: str) -> None:
    """Set the active prolab."""
    config = load_config()
    config.active.prolab = name
    save_config(config)


def clear_active_prolab() -> None:
    """Clear the active prolab."""
    config = load_config()
    config.active.prolab = None
    save_config(config)
