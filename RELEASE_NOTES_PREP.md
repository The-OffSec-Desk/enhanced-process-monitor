# ELPM 2.0.0 Release Preparation Findings

## Runtime dependencies and minimum Python

The default TUI directly imports `psutil`, `textual`, and `rich` (Rich is a
Textual dependency). The current `src/requirements.txt` specifies
`psutil>=5.9.0` and `textual==8.2.8`; `psutil 7.1.0` and `textual 8.2.8` are
the versions recorded by this checkout's dependency files/build artifacts.
The host has Python 3.14.4, psutil 7.1.0, and Anthropic 1.15.0 installed;
Textual is not installed in the host interpreter. The previous TUI migration
notes record successful Textual 8.2.8 checks on Python 3.14.4.

Python 3.9 is the TUI's real minimum: all 158 Python source files parse using
the Python 3.9 grammar, `diagnose.py` checks for 3.9+, and PyPI metadata for
Textual 8.2.8 declares `Requires-Python: >=3.9,<4.0`. Psutil 7.1.0 supports
Python 3.6+. The optional Anthropic 1.15.0 SDK requires Python 3.10+, so it
must not raise the base TUI's minimum; it belongs to an optional agent
dependency set. The current unpinned `anthropic` requirement is not a
reproducible version declaration.

Optional/system requirements:

- PyQt6 is required only for `--gui`; host version is 6.10.2. The current GUI
  requirements allow `PyQt6>=6.5.0`.
- The optional agent layer uses the `anthropic` Python package and reads
  `ANTHROPIC_API_KEY`; there is no config-file lookup. Never put a key in
  documentation, logs, or test output.
- The optional eBPF sensor requires the `bpftrace` executable and the ability
  to authorize its current `sudo bpftrace ...` invocation. The installer must
  not run ELPM as root.
- The complete transitive Python dependency set must come from the generated
  lockfile; Textual currently brings in Rich, platformdirs, Pygments,
  markdown-it-py, mdit-py-plugins, and typing-extensions.

## Version references and source of truth

- `src/elpm_main.py` currently defines `VERSION = "1.1.0"` and uses it for
  `--version` and the optional Qt application version.
- `src/elpm/tui/widgets/header.py` independently displays `ELPM v1.1.0`.
- At inspection time, the root `README.md`, `src/CHANGELOG.md`, and
  `src/BUTTON_COLORS.md` mentioned 1.1.0. The documentation has since moved to
  `docs/CHANGELOG.md` and `docs/gui/BUTTON_COLORS.md`, and the root README now
  reflects 2.0.0. `src/AppImageBuilder.yml` had a stale `1.0` packaging
  version.
- `src/diagnose.py`, `src/com.theoffsecdesk.ELPM.desktop`, and
  `src/com.theoffsecdesk.ELPM.yaml` do not currently define/display 1.1.0.
  The desktop file has no standard application-version field.

Proposed single source of truth: `__version__ = "2.0.0"` in
`src/elpm/__init__.py`. Python display sites and setuptools metadata should
read it; documentation and non-Python packaging descriptors should be updated
to 2.0.0 where they actually carry a release version.

## Tracked generated files

`git ls-files` shows no tracked `venv/`, `.venv/`, `build/`, `dist/`, or
`build-dir/`. It does show tracked generated/build content:

- `src/assets/icons/.flatpak-builder/` (Flatpak build/cache output)
- `__pycache__` and `.pyc` files under `src/gui/`, `src/gui/views/`,
  `src/gui/widgets/`, and `src/models/`
- Four binary wheels under `src/wheels/` (psutil and PyQt6 build artifacts)

These are not required as checked-in runtime sources and should be ignored and
removed from the Git index without deleting the local files. Ignore rules
should also cover `.venv/`, `venv/`, `build/`, `dist/`, `build-dir/`, wheels,
Flatpak caches, Python bytecode, and common packaging metadata.

## Runtime data and installation paths

- `SensorCore` and the Qt sensor worker default to the relative path
  `sensors/sensor.bt`. The original `src/run_elpm.sh` changed directory to
  `src/` before starting the TUI; it now forwards to the root checkout runner.
- The Qt GUI computes its icon path relative to `elpm_main.py` at
  `assets/icons/ELPM-preview.png`. The TUI loads its CSS relative to
  `elpm/tui/app.py`.
- There is no current Python package installation configuration. A plain
  installed entry point launched from another working directory would not
  resolve the sensor's relative path. The installer/packaging entry point
  needs to run with the installed application data directory as its working
  directory and include the icon, stylesheet, and `sensors/sensor.bt`.

## Agent configuration

`src/agent/agent_client.py` reads `ANTHROPIC_API_KEY` from the process
environment and has no separate config file. The key must never be shown or
recorded. The sensor imports the agent module at startup and marks it
unavailable only when that import raises `ImportError`; the optional agent
extra therefore needs explicit configuration guidance.

## Existing launchers and packaging

- The original `src/run_elpm.sh` expected a sibling `../venv`, did not create
  or repair it, and only started `python -m elpm.tui`; it has been replaced by
  a forwarding wrapper to the root checkout runner.
- `src/run_elpm.bat` uses the ambient Python and `pip install`, so it does not
  provide the requested isolated installation. Windows support is therefore
  unsupported/experimental unless it is separately replaced and verified.
- `src/AppImageBuilder.yml` contains a maintainer-specific absolute source
  path and a stale 1.0 version; it is not a working public build recipe.
- `src/ELPM.spec` is a GUI-era PyInstaller spec with no bundled data files.
- `src/com.theoffsecdesk.ELPM.yaml` is a Flatpak manifest that installs the
  old runner and bundled wheel directory; it has not been validated against
  the current default TUI.
- `src/com.theoffsecdesk.ELPM.desktop` executes `run_elpm.sh` by name without
  installing a wrapper or setting a working directory; this is not reliable
  desktop integration for an installed copy.

These legacy descriptors should be clearly identified as stale/experimental
or updated only where they are directly necessary for the supported install.

## Repository state and release-history evidence

The Git remote is
`git@github.com:The-OffSec-Desk/enhanced-process-monitor.git`; its HTTPS
equivalent is `https://github.com/The-OffSec-Desk/enhanced-process-monitor`.
The latest release tag is `v1.1.0`. The untagged history since that release
contains the TUI migration checkpoint and extraction of UI-independent core
logic, plus the recent SIGKILL `K` binding. The release changelog should use
those committed changes and should not claim unverified installer/platform
support.

The repository's existing screenshots are all named and dated from the
GUI-era project period; no verified TUI screenshot is present. Keep them under
an explicitly labelled optional-GUI section and provide a marked placeholder
under `docs/img/` for a future TUI capture.
