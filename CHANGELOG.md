# Changelog

All notable changes to htb-admin are documented here.

## [Unreleased]

## [0.1.2] - 2026-04-13

### Fixed
- Atomic `/etc/hosts` writes — temp file + `os.replace` prevents partial writes on crash
- IP and hostname validation in hosts manager blocks injection of malformed values
- `add_entry` refuses to modify non-managed hosts lines (raises `PermissionError` with a clear message)
- `has_entry` is now an exact token match — no false positives from substrings
- URL-encoded query parameters in search endpoints (was building raw f-string URLs)
- Download routing: external pre-signed URLs (S3) no longer receive the bearer token
- Removed congratulations-text sniffing from flag submission — only HTTP status/JSON fields are used
- Pydantic `validate_assignment=True` on all config models catches bad values at write time
- `htb-admin init` rejects tokens with whitespace, non-ASCII characters, or suspicious length
- VPN search paths are now user-configurable (`preferences.vpn_search_paths`); hardcoded path removed
- `TeamMember` `user_owns`/`system_owns` accept API alias variants via `AliasChoices`
- `config set` command renamed internally to avoid shadowing Python built-in `set`

### Added
- `HTBClient.stream()` context manager for authenticated binary streaming (challenges, sherlocks)
- 40 tests for `HostsManager` covering atomicity, validation, collision detection, and vhost handling

## [0.1.1] - 2025-11-10

### Added
- Initial public release
- Machine management: spawn, stop, reset, submit flags, VPN connection detection
- Challenge management: list, info, download, submit flags
- Sherlock management: list, info, download evidence, submit task answers
- ProLab management: list, info, progress, flag submission
- User and team profile lookup
- VPN server listing and config download
- `/etc/hosts` auto-management for active machines
- Keyring-backed API token storage
- Rich-formatted output for all commands
- Scheduled release waiting (`--wait-release`)
