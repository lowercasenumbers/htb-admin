"""Configuration management for htb-admin."""

import os
from pathlib import Path
from typing import Any

import keyring
import yaml
from pydantic import BaseModel, Field


class APIConfig(BaseModel):
    """API configuration."""

    base_url: str = "https://labs.hackthebox.com/api/v4"
    timeout: int = 30


class HostsConfig(BaseModel):
    """Hosts file configuration."""

    auto_update: bool = True
    backup_enabled: bool = True
    hosts_file: str = Field(default_factory=lambda: _get_default_hosts_file())


class HooksConfig(BaseModel):
    """Hooks configuration."""

    enabled: bool = True
    post_spawn: str | None = None
    pre_stop: str | None = None
    post_submit: str | None = None
    timeout: int = 300


class AutomationConfig(BaseModel):
    """Automation configuration."""

    create_project_dir: bool = True
    project_dir_template: str = "~/htb/machines/{machine_name}"
    project_subdirs: list[str] = ["recon", "exploit", "loot", "screenshots"]


class PreferencesConfig(BaseModel):
    """User preferences."""

    output_format: str = "table"  # table, json, yaml
    timezone: str = "UTC"
    color_output: bool = True


class CacheConfig(BaseModel):
    """Cache configuration."""

    enabled: bool = True
    ttl: int = 300


class NotificationsConfig(BaseModel):
    """Notifications configuration."""

    enabled: bool = True
    method: str = "desktop"  # desktop, webhook
    on_spawn: bool = True
    on_release: bool = True
    webhook_url: str | None = None


class ActiveConfig(BaseModel):
    """Active item tracking."""

    machine: str | None = None
    prolab: str | None = None


class Config(BaseModel):
    """Main configuration model."""

    api: APIConfig = Field(default_factory=APIConfig)
    hosts: HostsConfig = Field(default_factory=HostsConfig)
    hooks: HooksConfig = Field(default_factory=HooksConfig)
    automation: AutomationConfig = Field(default_factory=AutomationConfig)
    preferences: PreferencesConfig = Field(default_factory=PreferencesConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    notifications: NotificationsConfig = Field(default_factory=NotificationsConfig)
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
        config_dir = Path.home() / ".config" / "htb-admin"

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
