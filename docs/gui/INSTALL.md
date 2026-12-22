# ELPM Installation

> **Legacy GUI-only reference.** These setup steps predate the current
> installer. Use the [current installation guide](../INSTALL.md).

ELPM's default interface is a Textual terminal UI. Python 3.9 or newer is
required. The optional PyQt6 desktop GUI uses the same shared process and
sensor core.

## Install terminal UI

From this directory:

```bash
python3 -m venv ../venv
../venv/bin/python -m pip install -r requirements.txt
../venv/bin/python elpm_main.py
```

The Linux/macOS launcher uses `../venv/bin/python` and does not install
dependencies:

```bash
./run_elpm.sh
```

On Windows, run `run_elpm.bat`.

## Install and run the desktop GUI

Install the extra dependency set in the project virtual environment and select
the GUI explicitly:

```bash
../venv/bin/python -m pip install -r requirements-gui.txt
../venv/bin/python elpm_main.py --gui
```

The Linux/macOS launcher passes `--gui` to the same virtual-environment
interpreter.

## Command-line options

```text
--gui                 Launch the PyQt6 desktop application
--interval SECONDS    Set active-tab refresh interval (positive number)
--ascii               Use ASCII-only detail bars in the terminal UI
--version             Print the application version
```

## Sensor requirements

The TUI starts the bpftrace sensor in a background thread. Live collection
requires `bpftrace` and permission to run it through `sudo`. The Anthropic
agent package is listed in `requirements.txt`; when the agent import is
unavailable, the TUI displays `agent: off` and the remaining tabs continue to
work.

## Troubleshooting

- Check `python3 --version`; Textual 8.2.8 declares support for Python
  `>=3.9,<4.0`, including the project's Python 3.14.4 runtime.
- If the terminal UI cannot import Textual, run
  `python3 -m pip install -r requirements.txt` in the same interpreter used to
  launch ELPM.
- If `--gui` cannot import PyQt6, install `requirements-gui.txt`.
- If the sensor reports an error, verify `bpftrace` is installed and the
  current user can authorize the sensor command.
- Run `python3 diagnose.py` from this directory to inspect the Python
  environment and available dependencies.
