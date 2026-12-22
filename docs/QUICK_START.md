# ELPM Quick Start

ELPM's default interface is a Textual terminal UI. Python 3.9 or newer is
required.

## Install

For a regular Linux installation:

```bash
git clone https://github.com/The-OffSec-Desk/enhanced-process-monitor.git
cd enhanced-process-monitor
./install.sh
```

To run directly from a checkout instead:

```bash
./run_elpm.sh
```

The first checkout launch creates `.venv` and installs the hash-locked
dependencies. See the [installation guide](INSTALL.md) for pipx, manual
virtual-environment, optional GUI, and uninstall instructions.

## Run options

```bash
elpm
elpm --interval 1.5
elpm --ascii
elpm --gui
elpm --version
```

`--interval` must be positive and controls active-tab refreshes. `--ascii`
uses ASCII-only process detail bars. `--gui` selects the optional PyQt6
desktop interface.

## Tabs

1. **Processes**: sortable process table, filtering, details, process actions,
   and CSV export.
2. **Process Tree**: searchable process hierarchy.
3. **Network**: interface counters and current connections.
4. **System**: current CPU, memory, disk I/O, and network I/O values.
5. **Activity**: process search and action history.
6. **Covert Channel**: permission-bit event clusters reported by the sensor.

Historical graphs are available in the optional desktop GUI, not in the TUI.
Sensor collection requires `bpftrace` and permission to run the existing
sensor command through `sudo`; the other tabs remain available without it.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| `1`-`6` | Switch tabs when focus is outside a text field |
| `r` | Refresh the active tab |
| `p` | Pause or resume automatic refresh |
| `k` / `Shift+K` | Confirm SIGTERM / SIGKILL |
| `s` / `c` | Confirm SIGSTOP / SIGCONT |
| `n` | Change selected process priority |
| `e` | Export the filtered process list to CSV |
| `Enter` / `d` | Show process details |
| `x` | Clear activity history |
| `?` | Show help |
| `q` | Quit |

Signal and priority actions ask for confirmation. Process collection and
actions run outside the UI thread.

## If something goes wrong

- Confirm the selected interpreter is Python 3.9 or newer.
- After the checkout launcher has created `.venv`, run
  `(cd src && ../.venv/bin/python diagnose.py)` to inspect dependencies.
- If sensor collection is unavailable, check `bpftrace` and authorization;
  the rest of ELPM can still run.
- If the optional agent is unavailable, check that its extra is installed and
  `ANTHROPIC_API_KEY` is configured.

See [Troubleshooting](TROUBLESHOOTING.md) for more.
