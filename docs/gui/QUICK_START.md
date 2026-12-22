# ELPM Quick Start

> **Legacy GUI-only reference.** This launch guide predates the current
> installer and default TUI. Use the [current quick start](../QUICK_START.md).

The Textual terminal UI is the default. Python 3.9 or newer is required.

## Install

From the `src` directory, create the project virtual environment and install the
terminal dependencies:

```bash
python3 -m venv ../venv
../venv/bin/python -m pip install -r requirements.txt
```

To also install the optional PyQt6 desktop GUI:

```bash
../venv/bin/python -m pip install -r requirements-gui.txt
```

The Linux/macOS launcher uses `../venv/bin/python` and does not install
dependencies:

```bash
./run_elpm.sh
./run_elpm.sh --gui
```

On Windows, run `run_elpm.bat`. The terminal UI is the default; `--gui` selects
the PyQt6 desktop application.

## Run options

```bash
../venv/bin/python elpm_main.py
../venv/bin/python elpm_main.py --interval 1.5
../venv/bin/python elpm_main.py --ascii
../venv/bin/python elpm_main.py --gui
../venv/bin/python elpm_main.py --version
```

`--interval` must be a positive number and controls active-tab refreshes.
`--ascii` uses plain ASCII in process details.

## Tabs

1. **Processes**: sortable process table, filters, details, signal/nice actions,
   and CSV export.
2. **Process Tree**: searchable hierarchy with expand/collapse controls.
3. **Network**: interface counters and current connections.
4. **System**: current CPU, memory, disk I/O, and network I/O values. Historical
   graph traces and min/average/max summaries remain available only in the GUI.
5. **Activity**: search and process-action history.
6. **Covert Channel**: flagged permission-bit clusters from the bpftrace sensor.

The sensor is started with the TUI and may ask for permission to run
`bpftrace`. If Anthropic is unavailable, the header displays `agent: off`;
sensor classification will be unavailable, but the rest of the monitor remains
usable.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| `1`-`6` | Switch tabs when focus is outside a text field |
| `r` | Refresh the active tab |
| `p` | Pause/resume automatic refresh |
| `k` / `Shift+K` | Confirm SIGTERM / SIGKILL |
| `s` / `c` | Confirm SIGSTOP / SIGCONT |
| `n` | Change selected process priority |
| `e` | Export the filtered process list to CSV |
| `Enter` / `d` | Show selected process details when the terminal is narrower than 120 columns |
| `x` | Clear activity history |
| `?` | Show help |
| `q` | Quit |

At 120 columns or wider, process details stay visible beside the table. Signal
actions always ask for confirmation. Process collection and actions run outside
the UI thread. Process table updates retain row identity, selection, and its
scroll position.

## Troubleshooting

- Confirm the project interpreter is Python 3.9 or newer.
- Install the terminal requirements with
  `../venv/bin/python -m pip install -r requirements.txt`.
- If `--gui` fails to import PyQt6, install `requirements-gui.txt`.
- If the sensor reports an error, check that `bpftrace` is installed and the
  current user can run it through `sudo`.

For the full desktop interface, see [README_PYQT.md](README_PYQT.md).
