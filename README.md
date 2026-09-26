# HTB Admin

A command-line tool for HackTheBox administration and automation, designed for competitive users and penetration testers.

> **Note:** Primarily developed and tested on Linux. Windows support is limited, especially for features requiring elevated privileges (hosts file management).

## Features

- 🚀 **Machine Management** - List, start, stop, and reset machines
- 🎯 **Challenge Management** - List, download, start/stop Docker instances, submit flags
- 🔬 **ProLab Support** - Manage Pro Labs, track progress, submit flags
- 📝 **Automatic Hosts File** - Auto-update `/etc/hosts` with machine IPs
- 🌐 **Virtual Host Support** - Manage vhosts as you discover them
- ⏱️ **Competitive Mode** - Wait-for-release with auto-detection and countdown
- 📊 **User/Team Info** - View profiles, stats, and rankings
- 🔧 **Flexible Configuration** - YAML-based configuration
- 🔒 **Secure** - API tokens stored in system keyring

---

## Installation

### Using uv (Recommended)

[uv](https://github.com/astral-sh/uv) is a fast Python package installer:

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install htb-admin
uv tool install git+https://gitlab.com/lowercasenumbers/htb-admin.git
```

### From Source

```bash
git clone https://gitlab.com/lowercasenumbers/htb-admin.git
cd htb-admin
uv pip install -e .
```

---

## Getting Started

### 1. Initialize

```bash
htb-admin init
```

This will:
- Prompt for your HTB API token ([get it here](https://app.hackthebox.com/account-settings))
- Test your connection
- Create default configuration

### 2. Start Hacking

**Machines:**
```bash
# Start a machine
htb-admin machine start sau

# View info
htb-admin machine info

# Submit a flag (auto-detects active machine)
htb-admin machine submit <flag> --difficulty 7

# Stop when done
htb-admin machine stop
```

**Challenges:**
```bash
# List challenges
htb-admin challenge list --category Web

# Download and start a challenge
htb-admin challenge download <challenge-name> --unzip
htb-admin challenge start <challenge-name>

# Submit flag
htb-admin challenge submit <challenge-name> <flag> --difficulty 70
```

**Pro Labs:**
```bash
# List and set active prolab
htb-admin prolab list
htb-admin prolab use <prolab-name>

# Check your progress
htb-admin prolab status

# Submit flags
htb-admin prolab submit <flag>
```

---

## Command Reference

### Machine Management

#### `machine list`

List available HTB machines with filtering options.

```bash
# List active machines (default)
htb-admin machine list

# List retired machines (shows 20 most recent by default)
htb-admin machine list --retired

# List specific number of machines
htb-admin machine list --retired --limit 50
htb-admin machine list --retired -n 100

# Filter by OS
htb-admin machine list --os Linux
htb-admin machine list --os Windows --retired

# Filter by difficulty
htb-admin machine list --difficulty Easy
htb-admin machine list -d Hard

# Combine filters
htb-admin machine list --os Linux -d Medium
htb-admin machine list --retired --os Windows -d Insane -n 10

# List both active and retired
htb-admin machine list --active --retired
```

**Options:**
- `--active/--no-active` - Include active machines (default: true)
- `--retired` - Include retired machines
- `--limit`, `-n` - Max machines to show (default: 20 for retired, all for active)
- `--os` - Filter by OS (Linux, Windows)
- `--difficulty`, `-d` - Filter by difficulty (Easy, Medium, Hard, Insane)

---

#### `machine start`

Start (spawn) a machine instance.

```bash
# Start a machine
htb-admin machine start <machine-name>

# Start without updating hosts file
htb-admin machine start <machine-name> --no-hosts

# Advanced options
htb-admin machine start <machine-name> \
  --max-retries 60 \
  --retry-delay 15
```

**Options:**
- `--no-hosts` - Don't update hosts file
- `--max-retries` - Max retries to wait for IP (default: 50)
- `--retry-delay` - Seconds between retries (default: 10)
- `--release` - Target the upcoming release: auto-detect the unreleased machine and wait for its release time (see [Competitive Mode](#competitive-mode)). The legacy spelling `--wait-release` is still accepted but deprecated.
- `--release-time` - Manual release time override
- `--daemon` - Run in background

**Note:** Command is named `start` but may be renamed to `spawn` in future versions.

---

#### `machine stop`

Stop an active machine instance.

```bash
# Stop specific machine
htb-admin machine stop <machine-name>

# Stop currently active machine (auto-detect)
htb-admin machine stop
```

---

#### `machine reset`

Reset a machine instance.

```bash
# Reset specific machine
htb-admin machine reset <machine-name>

# Reset currently active machine (auto-detect)
htb-admin machine reset
```

---

#### `machine info`

Display detailed machine information.

```bash
# Show machine info
htb-admin machine info <machine-name>

# Show currently active machine info (auto-detect)
htb-admin machine info
```

---

#### `machine submit`

Submit a flag for a machine.

```bash
# Submit flag for currently active machine (auto-detect)
htb-admin machine submit <flag>

# Submit flag for specific machine
htb-admin machine submit <flag> <machine-name>

# Submit with difficulty rating (1-10)
htb-admin machine submit <flag> --difficulty 7
htb-admin machine submit <flag> <machine-name> --difficulty 7
```

**Options:**
- `--difficulty` - Rate machine difficulty (1-10, optional)

**Note:** Machine name is optional. If not specified, the command will auto-detect and submit for your currently active machine.

---

### Hosts File Management

Manage `/etc/hosts` entries for HTB machines. **Requires sudo/root privileges.**

#### `machine hosts add`

```bash
# Add machine to hosts file
sudo htb-admin machine hosts add <machine-name>
```

#### `machine hosts remove`

```bash
# Remove machine from hosts file
sudo htb-admin machine hosts remove <machine-name>
```

#### `machine hosts list`

```bash
# List all HTB entries in hosts file
htb-admin machine hosts list
```

---

### Virtual Host Management

Manage virtual host entries for discovered subdomains. **Requires sudo/root privileges.**

#### `machine vhost add`

```bash
# Add vhost for a machine
sudo htb-admin machine vhost add <machine-name> <domain>

# Example
sudo htb-admin machine vhost add sau app.sau.htb
sudo htb-admin machine vhost add sau admin.sau.htb
```

#### `machine vhost remove`

```bash
# Remove vhost
sudo htb-admin machine vhost remove <machine-name> <domain>
```

#### `machine vhost list`

```bash
# List all vhosts
htb-admin machine vhost list

# List vhosts for specific machine
htb-admin machine vhost list <machine-name>
```

---

### Challenge Management

Manage HackTheBox challenges including listing, downloading files, starting Docker instances, and submitting flags.

#### `challenge list`

List available challenges.

```bash
# List active challenges
htb-admin challenge list

# List retired challenges
htb-admin challenge list --retired

# Filter by category
htb-admin challenge list --category Web
htb-admin challenge list --category Crypto --retired

# Limit results
htb-admin challenge list --limit 50
```

**Options:**
- `--category`, `-c` - Filter by category (Web, Crypto, Pwn, Reversing, etc.)
- `--retired`, `-r` - Include retired challenges
- `--limit`, `-l` - Maximum number to show

---

#### `challenge info`

Display detailed challenge information.

```bash
# Show challenge details
htb-admin challenge info <challenge-name>

# Show by ID
htb-admin challenge info 123

# Show raw API response
htb-admin challenge info <challenge-name> --debug
```

---

#### `challenge download`

Download challenge files.

```bash
# Download challenge files
htb-admin challenge download <challenge-name>

# Download and auto-extract
htb-admin challenge download <challenge-name> --unzip

# Specify output directory
htb-admin challenge download <challenge-name> --output ~/challenges/
```

**Options:**
- `--output`, `-o` - Output directory
- `--unzip`, `-u` - Extract files after download (uses password: hackthebox)

**Note:** Challenge files are ZIP-encrypted with password `hackthebox`

---

#### `challenge start`

Start a challenge Docker instance.

```bash
# Start challenge instance
htb-admin challenge start <challenge-name>

# Wait for challenge release (competitive mode)
htb-admin challenge start --release

# Start specific challenge at release time
htb-admin challenge start <challenge-name> --release

# Override release time
htb-admin challenge start <challenge-name> \
  --release \
  --release-time "2026-01-30 18:00:00"

# Run in background
htb-admin challenge start --release --daemon
```

**Options:**
- `--release` - Target the upcoming release: auto-detect the unreleased challenge and wait for its release time. The legacy spelling `--wait-release` is still accepted but deprecated.
- `--release-time` - Manual release time override
- `--daemon`, `-d` - Run in background mode

---

#### `challenge stop`

Stop a challenge Docker instance.

```bash
# Stop challenge instance
htb-admin challenge stop <challenge-name>
```

---

#### `challenge submit`

Submit a flag for a challenge.

```bash
# Submit flag
htb-admin challenge submit <challenge-name> <flag>

# Submit with difficulty rating (10-100, multiples of 10)
htb-admin challenge submit <challenge-name> <flag> --difficulty 70
```

**Options:**
- `--difficulty`, `-d` - Difficulty rating (10-100 in multiples of 10)

---

#### `challenge categories`

List all challenge categories.

```bash
# Show available categories
htb-admin challenge categories
```

---

### ProLab Management

Manage HackTheBox Pro Labs including tracking progress, managing active labs, and submitting flags.

#### `prolab list`

List available Pro Labs.

```bash
# List all prolabs
htb-admin prolab list

# Show only active prolabs
htb-admin prolab list --active
```

**Options:**
- `--active`, `-a` - Show only active prolabs

---

#### `prolab use`

Set the active Pro Lab for subsequent commands.

```bash
# Set active prolab
htb-admin prolab use <prolab-name>

# Clear active prolab
htb-admin prolab use --clear
```

**Note:** Setting an active Pro Lab allows you to omit the prolab name in other commands.

---

#### `prolab active`

Show the currently active Pro Lab.

```bash
# Display active prolab
htb-admin prolab active
```

---

#### `prolab info`

Display detailed Pro Lab information.

```bash
# Show info for active prolab
htb-admin prolab info

# Show info for specific prolab
htb-admin prolab info <prolab-name>

# Show by ID
htb-admin prolab info 5

# Show with debug info
htb-admin prolab info <prolab-name> --debug
```

---

#### `prolab status`

Display your progress and status in a Pro Lab.

```bash
# Show status for active prolab
htb-admin prolab status

# Show status for specific prolab
htb-admin prolab status <prolab-name>

# Show with debug info
htb-admin prolab status <prolab-name> --debug
```

Shows completed flags, progress percentage, and remaining objectives.

---

#### `prolab reset`

Request a reset for a Pro Lab.

```bash
# Reset active prolab (with confirmation)
htb-admin prolab reset

# Reset specific prolab
htb-admin prolab reset <prolab-name>

# Skip confirmation
htb-admin prolab reset <prolab-name> --yes
```

**Options:**
- `--yes`, `-y` - Skip confirmation prompt

---

#### `prolab submit`

Submit a flag for a Pro Lab.

```bash
# Submit flag for active prolab
htb-admin prolab submit <flag>

# Submit flag for specific prolab
htb-admin prolab submit <flag> <prolab-name>
```

**Note:** If you have an active Pro Lab set with `prolab use`, you can omit the prolab name.

---

### User & Team Information

#### `user info`

Display user profile and statistics.

```bash
# View your own profile
htb-admin user info

# View another user's profile
htb-admin user info <username>

# Show debug information
htb-admin user info <username> --debug
```

---

#### `team info`

Display team information.

```bash
# View team details
htb-admin team info <team-name-or-id>

# Show debug information
htb-admin team info <team-name-or-id> --debug
```

---

### Configuration Commands

#### `config show`

```bash
# Show all configuration
htb-admin config show
```

#### `config get`

```bash
# Get specific configuration value
htb-admin config get hosts.auto_update
htb-admin config get api.timeout
```

#### `config set`

```bash
# Set configuration value
htb-admin config set hosts.auto_update true
htb-admin config set api.timeout 60
```

---

## Configuration

Configuration file location:
- **Linux/Mac**: `~/.config/htb-admin/config.yaml`
- **Windows**: `%APPDATA%\htb-admin\config.yaml`

### Example Configuration

```yaml
api:
  base_url: https://labs.hackthebox.com/api/v4
  timeout: 30

hosts:
  auto_update: true          # Auto-update hosts file when starting machines
  backup_enabled: true       # Backup hosts file before modifications

preferences:
  output_format: table       # table, json, yaml
  color_output: true

project:
  create_project_dir: true
  project_dir_template: "~/htb/machines/{machine_name}"
  project_subdirs:
    - recon
    - exploit
    - loot
    - screenshots
```

---

## Hooks

Hooks let you run shell commands automatically at lifecycle events. All hooks receive a standard set of environment variables describing the machine.

### Environment Variables

| Variable | Description | Example |
|---|---|---|
| `HTB_MACHINE_NAME` | Machine name | `Lame` |
| `HTB_MACHINE_IP` | Assigned IP address | `10.10.11.42` |
| `HTB_HOSTNAME` | `.htb` hostname | `lame.htb` |
| `HTB_MACHINE_OS` | Operating system | `Linux` |
| `HTB_MACHINE_DIFFICULTY` | Difficulty rating | `Easy` |

`post_submit` hooks also receive:

| Variable | Description |
|---|---|
| `HTB_FLAG` | The accepted flag value |

### Hook Events

| Event | When it fires | Config key |
|---|---|---|
| `post_spawn` | After machine starts and IP is assigned, after `/etc/hosts` is updated | `hooks.post_spawn` |
| `pre_stop` | Before a machine is stopped | `hooks.pre_stop` |
| `post_submit` | After a flag is accepted | `hooks.post_submit` |

### Configuration

Hooks are configured by editing the config file directly — `htb-admin init` only enables/disables hooks as a group, it does not prompt for hook commands.

Config file location:
- **Linux/Mac**: `~/.config/htb-admin/config.yaml`
- **Windows**: `%APPDATA%\htb-admin\config.yaml`

```yaml
hooks:
  enabled: true
  post_spawn: "notify-send 'HTB' '$HTB_MACHINE_NAME is up at $HTB_MACHINE_IP'"
  pre_stop: "~/htb/scripts/backup-notes.sh"
  post_submit: "echo '$HTB_FLAG' >> ~/htb/flags.txt"
  timeout: 300   # seconds before a hook is killed
```

### One-off Hook with `--run`

Run a command once for the current `machine start` without touching the config:

```bash
sudo htb-admin machine start Lame --run "rustscan -a \$HTB_MACHINE_IP -- -sV"
```

The `--run` command fires after `/etc/hosts` is updated, so you can use `$HTB_HOSTNAME` in your script:

```bash
sudo htb-admin machine start Lame --run "nmap -sV \$HTB_HOSTNAME"
```

Both `hooks.post_spawn` (from config) and `--run` fire on the same start — config hook first, then `--run`.

### Examples

**Auto-scan on spawn:**
```yaml
hooks:
  post_spawn: "nmap -sC -sV -oA ~/htb/machines/$HTB_MACHINE_NAME/nmap/initial $HTB_MACHINE_IP"
```

**Backup notes before stopping:**
```yaml
hooks:
  pre_stop: "tar czf ~/htb/machines/$HTB_MACHINE_NAME/notes-backup.tar.gz ~/htb/machines/$HTB_MACHINE_NAME/notes/"
```

**Log submitted flags:**
```yaml
hooks:
  post_submit: "echo \"$(date -u) $HTB_MACHINE_NAME $HTB_FLAG\" >> ~/htb/flags.log"
```

---

## Competitive Mode

For competitive users who want to start machines exactly at release time.

### Auto-Detection (Simplest)

```bash
# Auto-detects everything: machine name, release time, etc.
sudo htb-admin machine start --release
```

This will:
1. Auto-detect the upcoming machine release
2. Fetch release time from HTB API
3. Show live countdown timer
4. Start machine exactly at release
5. Auto-update hosts file

### Manual Machine Name

```bash
# If you know the machine name
sudo htb-admin machine start <machine-name> --release
```

### Manual Time Override

```bash
# Override release time (if API doesn't have it)
sudo htb-admin machine start <machine-name> \
  --release \
  --release-time "2025-11-09 18:00:00"
```

### Background Mode

```bash
# Run in background (no interactive countdown)
sudo htb-admin machine start --release --daemon
```

### Example Output

```
✓ Detected upcoming release: Monitored
ℹ Auto-detected release time: 2025-11-09 18:00:00 UTC

Machine 'Monitored' releases at: 2025-11-09 18:00:00 UTC

       Machine: Monitored
  Release Time: 2025-11-09 18:00:00 UTC
Time Remaining: 2h 15m 30s

[countdown continues...]

Release time reached! Starting Monitored...
✓ Machine started successfully!
IP: 10.10.11.247
✓ Added to hosts file: 10.10.11.247 monitored.htb
```

Press `Ctrl+C` to cancel the countdown at any time.

---

## Roadmap

### Completed ✓
- [x] Machine management (list, start, stop, reset)
- [x] Challenge management (list, download, Docker instances, submit)
- [x] ProLab support (list, progress tracking, flag submission)
- [x] Hosts file management
- [x] Virtual host support
- [x] Wait-for-release with auto-detection (machines & challenges)
- [x] User/team information
- [x] Configuration management
- [x] Machine filtering (OS, difficulty)
- [x] Challenge filtering (category, retired status)
- [x] Pagination for large result sets
- [x] Custom hooks/automation (post-spawn, pre-stop, post-submit)
- [x] JSON output format (`--output json`)

### Planned
- [ ] VPN management integration

---

## License

MIT

---

## Security

- API tokens are stored securely using the system keyring
- Never commit tokens or sensitive data to version control
- This tool is for **authorized testing only**

---

## Acknowledgments

Special thanks to [user0x1337](https://github.com/user0x1337) for creating [htb-operator](https://github.com/user0x1337/htb-operator), which provided inspiration for this project.

---

## Support

- **Issues**: [GitLab Issues](https://gitlab.com/lowercasenumbers/htb-admin/issues)
- **Documentation**: [README](https://gitlab.com/lowercasenumbers/htb-admin)

---

**Happy Hacking! 🚀**
