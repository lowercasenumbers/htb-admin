# HTB Admin

A Python-based command-line tool for HackTheBox administration and automation, designed for competitive users and penetration testers.

> **Note:** This tool is primarily developed and tested on Linux. Windows support is not tested and may have limited functionality, especially for features requiring elevated privileges (hosts file management).

## Features

- **Machine Management**: Start, stop, reset machines with a single command
- **Automatic Hosts Management**: Auto-update `/etc/hosts` with started machine IPs
- **Virtual Host Support**: Easily add vhosts as you discover them
- **Competitive Mode**: Wait-for-release starting for box releases with auto-detection
- **User Information**: Display user profiles and stats
- **Configuration**: Flexible YAML-based configuration
- **Secure**: API tokens stored securely in system keyring

## Installation

### Using uv (Recommended)

[uv](https://github.com/astral-sh/uv) is a fast Python package installer and resolver. Install it first if you don't have it:

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install htb-admin directly from GitLab
uv tool install git+https://gitlab.com/lowercasenumbers/htb-admin.git
```

### From Source (Development)

```bash
git clone https://gitlab.com/lowercasenumbers/htb-admin.git
cd htb-admin
uv pip install -e .
```

## Quick Start

### 1. Initialize

```bash
htb-admin init
```

This will:
- Prompt for your HTB API token (get it from https://app.hackthebox.com/profile/settings)
- Test your connection
- Set up default configuration

### 2. Start a Machine

```bash
# Start a machine
htb-admin machine start sau

# Hosts file is automatically updated (if configured)
# sau.htb will point to the machine's IP
```

### 3. Add Virtual Hosts

```bash
# As you discover vhosts during enumeration
sudo htb-admin machine vhost add sau app.sau.htb
sudo htb-admin machine vhost add sau admin.sau.htb
```

### 4. View Machine Info

```bash
htb-admin machine info sau
```

### 5. Submit Flags

```bash
htb-admin machine submit sau <your-flag> --difficulty 7
```

## Usage

### Machine Commands

```bash
# Start a machine
htb-admin machine start <machine-name>

# Get machine info
htb-admin machine info <machine-name>

# Stop/reset machine
htb-admin machine stop <machine-name>
htb-admin machine reset <machine-name>

# Submit flag
htb-admin machine submit <machine-name> <flag> [--difficulty 1-10]
```

### Hosts Management

```bash
# Add machine to hosts file (requires sudo)
sudo htb-admin machine hosts add <machine-name>

# Remove from hosts file
sudo htb-admin machine hosts remove <machine-name>

# List all HTB entries
htb-admin machine hosts list
```

### Virtual Host Management

```bash
# Add vhost (requires sudo)
sudo htb-admin machine vhost add <machine-name> <domain>

# Remove vhost
sudo htb-admin machine vhost remove <machine-name> <domain>

# List vhosts
htb-admin machine vhost list [machine-name]
```

### Information

```bash
# View your user info
htb-admin info user

# View another user's info
htb-admin info user <username>

# View machine info
htb-admin info machine <machine-name-or-id>

# View team info
htb-admin info team <team-name-or-id>
```

### Configuration

```bash
# Show all configuration
htb-admin config show

# Get specific value
htb-admin config get hosts.auto_update

# Set configuration
htb-admin config set hosts.auto_update true
```

### Version

```bash
# Show version information
htb-admin --version
htb-admin version
```

## Configuration

Configuration is stored in:
- **Linux/Mac**: `~/.config/htb-admin/config.yaml`
- **Windows**: `%APPDATA%\htb-admin\config.yaml`

Example configuration:

```yaml
api:
  base_url: https://labs.hackthebox.com/api/v4
  timeout: 30

hosts:
  auto_update: true
  backup_enabled: true

preferences:
  output_format: table  # table, json, yaml
  color_output: true
```

## Competitive User Workflow

The tool is designed for competitive HTB users who want to automate their workflow:

```bash
# Wait for release and auto-start
sudo htb-admin machine start --wait-release

# This will:
# 1. Auto-detect upcoming machine and release time from HTB API
# 2. Show live countdown until release
# 3. Start exactly at release time
# 4. Update hosts file automatically
```

## Development

### Setup Development Environment

```bash
git clone https://gitlab.com/lowercasenumbers/htb-admin.git
cd htb-admin

# Install with dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest

# Format code
black src/

# Lint
ruff check src/

# Type check
mypy src/
```

## Roadmap

### Phase 1: Foundation
- [x] Basic CLI structure
- [x] API client
- [x] Machine starting
- [x] Hosts file management
- [x] Vhost support
- [x] Configuration management

### Phase 2: Core Features (Current)
- [x] Wait-for-release with auto-detection
- [x] Live countdown timers
- [ ] Improved error handling
- [ ] Progress indicators

## License

MIT

## Contributing

Contributions are welcome! Please read the contributing guidelines first.

## Security

API tokens are stored securely using the system keyring. Never commit tokens or sensitive data to version control.

## Acknowledgments

Special thanks to [user0x1337](https://github.com/user0x1337) for creating [htb-operator](https://github.com/user0x1337/htb-operator), which provided inspiration and ideas that helped shape this project.

## Disclaimer

This tool is for authorized testing only. Always ensure you have permission before testing any system.

## Wait-for-Release Feature

### Quick Start - Competitive Users

The simplest way to wait for and auto-start the next machine release:

```bash
# One command - auto-detects everything!
sudo htb-admin machine start --wait-release
```

This will:
1. **Auto-detect** the upcoming machine (HTB only has one unreleased machine at a time)
2. **Fetch release time** from the HTB API automatically
3. Show a **live countdown** timer
4. **Start exactly** when the machine is released
5. **Update /etc/hosts** automatically with the machine's IP

### Alternative Usage Modes

If you know the machine name:
```bash
sudo htb-admin machine start <machine-name> --wait-release
```

With manual time override (if API doesn't have release time):
```bash
sudo htb-admin machine start <machine-name> --wait-release --release-time "2025-11-09 18:00:00"
```

Background mode (no interactive countdown):
```bash
sudo htb-admin machine start --wait-release --daemon
```

### Example Output

```
✓ Detected upcoming release: Monitored
ℹ Auto-detected release time: 2025-11-09 18:00:00 UTC

Machine 'Monitored' releases at: 2025-11-09 18:00:00 UTC

       Machine: Monitored
  Release Time: 2025-11-09 18:00:00 UTC
Time Remaining: 2h 15m 30s

[countdown continues until release time...]

Release time reached! Starting Monitored...
✓ Machine started successfully!
IP: 10.10.11.247
✓ Added to hosts file: 10.10.11.247 monitored.htb
```

Press `Ctrl+C` at any time to cancel the countdown.

