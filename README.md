<div align="center"><img src="src/assets/icons/ELPM-preview.png" alt="ELPM logo" width="180"/></div>

# ELPM - Enhanced Linux Process Monitor

**Version 2.0.0** | Linux process and system monitoring with a Textual terminal
interface and an optional PyQt6 desktop GUI.

## Overview

ELPM presents live process, system, network, and sensor information in a
keyboard-driven terminal UI. The default installation is TUI-first; the
desktop GUI is an optional extra. Python 3.9 or newer is required.

## Highlights

- Process list, process tree, network, system, activity, and covert-channel
  tabs.
- Process filtering, details, confirmed process actions, and CSV export.
- Active-tab refresh interval and ASCII-only process details can be configured
  from the command line.
- Shared monitoring and process-action core for the TUI and optional GUI.
- Hash-locked dependencies for repeatable default and GUI installations.

## Requirements

- Linux.
- Python 3.9 or newer.
- `bpftrace` and authorization for the existing `sudo bpftrace` command to
  collect sensor events. The sensor is optional; the remaining tabs can run
  without it.
- PyQt6 only for the optional desktop GUI.

## Install

### Recommended Linux installation

```bash
git clone https://github.com/The-OffSec-Desk/enhanced-process-monitor.git
cd enhanced-process-monitor
./install.sh
```

The installer creates an isolated environment under
`~/.local/share/elpm`, installs the `elpm` command under `~/.local/bin`, and
adds desktop integration when available. It runs ELPM as the invoking user,
not as root.

Optional installer flags:

```bash
./install.sh --with-gui      # Include the optional PyQt6 desktop GUI
./install.sh --with-ebpf     # Offer to install bpftrace if it is missing
./install.sh --no-sudo       # Skip system package changes and print commands
./install.sh --no-desktop    # Skip desktop entries and icon integration
./install.sh --dry-run       # Print the plan without changing files
```

The installer asks before installing missing system packages. `--no-sudo`
prints the package-manager command instead; `--yes` pre-confirms installation,
but does not suppress any authentication prompt from the system package
manager.

### Run from a checkout

```bash
./run_elpm.sh
```

The launcher creates a project-local `.venv` and installs hash-locked
dependencies on first use.

### Install with pipx

```bash
pipx install .
```

To include the desktop GUI, use `pipx install '.[gui]'`.

For detailed options, manual virtual-environment setup, and removal, see the
[installation guide](docs/INSTALL.md).

## Run

After installation:

```bash
elpm
elpm --interval 1.5
elpm --ascii
elpm --gui
elpm --version
```

From a checkout, use `./run_elpm.sh` with the same options. The `--gui` option
starts the optional desktop interface; the default is always the terminal UI.

## Terminal UI

The TUI includes:

1. **Processes**: sortable process list, filtering, details, confirmed
   process actions, and CSV export.
2. **Process Tree**: searchable process hierarchy.
3. **Network**: interface counters and current connections.
4. **System**: current CPU, memory, disk I/O, and network I/O values.
5. **Activity**: process search and action history.
6. **Covert Channel**: permission-bit event clusters reported by the sensor.

Historical graphs remain available in the optional desktop GUI. See the
[quick start](docs/QUICK_START.md) for keyboard shortcuts and more usage
details.

### TUI Main Board

![Clearly marked placeholder; not an application screenshot](docs/img/ELPM_-_Enhanced_Linux_Process_Monitor_v2.0.0.svg)


## Optional PyQt6 desktop GUI

Install the GUI dependency set with `./install.sh --with-gui`, then launch
`elpm --gui`. From a checkout, use `./run_elpm.sh --gui`.

The following existing screenshots show the optional desktop GUI; they do not
represent the default TUI:

<details>
<summary>View legacy desktop GUI screenshots</summary>

![Optional PyQt6 GUI screenshot](<docs/img/gui/Screenshot From 2025-10-09 01-11-07.png>)

![Optional PyQt6 GUI screenshot](<docs/img/gui/Screenshot From 2025-10-09 15-15-45.png>)

![Optional PyQt6 GUI screenshot](<docs/img/gui/Screenshot From 2025-10-11 01-07-24.png>)

![Optional PyQt6 GUI screenshot](<docs/img/gui/Screenshot From 2025-10-16 01-34-01.png>)

![Optional PyQt6 GUI screenshot](<docs/img/gui/Screenshot From 2025-10-16 01-34-14.png>)

</details>

The [GUI documentation](docs/gui/README.md) is a legacy, GUI-only reference.

## Sensor and permissions

ELPM should be launched as a regular user. The existing sensor invokes
`sudo bpftrace` and may request authorization; installing or launching ELPM
does not make the application itself run as root. Sensor data is unavailable
when `bpftrace` is missing or authorization is declined, but the other tabs
remain usable.

The Anthropic-backed agent is optional and is not included in the default
dependency lock. It requires the `agent` extra and the `ANTHROPIC_API_KEY`
environment variable. The monitor remains usable when the optional agent is
not installed or configured.

## Update and uninstall

Update a source-checkout installation with:

```bash
git pull
./install.sh
```

Remove an installer-managed installation by running `./uninstall.sh` from
that checkout. The uninstaller removes manifest-owned files and preserves
unrelated user files. For pipx, use `pipx uninstall elpm`.

## Documentation

- [Documentation index](docs/INDEX.md)
- [Quick start](docs/QUICK_START.md)
- [Installation](docs/INSTALL.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [FAQ](docs/FAQ.md)
- [Changelog](docs/CHANGELOG.md)

## Development

The Python package configuration is in [`pyproject.toml`](pyproject.toml).
The default and GUI dependency sets are locked in
[`requirements.lock`](requirements.lock) and
[`requirements-gui.lock`](requirements-gui.lock). See the
[documentation index](docs/INDEX.md) for project and historical GUI
references.

## License

ELPM is distributed under the [MIT License](LICENSE).
