# ELPM TUI Migration Notes

> Historical implementation notes from the TUI migration. Repository paths,
> branch names, and verification details below describe that work at the time;
> use the [current documentation index](INDEX.md) for user guidance.

Baseline commit: `de8f683` (`chore: record clean baseline before TUI work`)
Branch: `tui-frontend`

## Repository map

```text
/
├── .gitignore                      Ignore rules
├── LICENSE                         Project license
├── README.md                       Repository landing page and documentation links
├── docs/img/gui/
│   ├── Screenshot From 2025-10-09 01-11-07.png
│   ├── Screenshot From 2025-10-09 15-15-45.png
│   ├── Screenshot From 2025-10-11 01-07-24.png
│   ├── Screenshot From 2025-10-16 01-34-01.png
│   └── Screenshot From 2025-10-16 01-34-14.png
└── src/
    ├── elpm_main.py                PyQt6 application entry point
    ├── test_imports.py             GUI/dependency smoke-check script
    ├── diagnose.py                 Environment, file, import, and dependency diagnostics
    ├── requirements.txt            Current PyQt6 and psutil requirements
    ├── run_elpm.sh                 Linux/macOS dependency-checking launcher
    ├── run_elpm.bat                Windows dependency-checking launcher
    ├── com.theoffsecdesk.ELPM.desktop  Desktop launcher entry
    ├── com.theoffsecdesk.ELPM.yaml Flatpak manifest
    ├── AppImageBuilder.yml         AppImage build configuration
    ├── ELPM.spec                   PyInstaller configuration
    ├── models/
    │   ├── __init__.py
    │   ├── process_model.py        ProcessModel, psutil process/system/network data,
    │   │                           byte formatting, and process-tree construction
    │   └── covert_cluster.py       Covert-cluster model module (currently empty)
    ├── gui/
    │   ├── __init__.py
    │   ├── main_window.py          Main window, tabs, cross-tab search, and timers
    │   ├── styles.py               Shared PyQt stylesheet and palette
    │   ├── covert_channel_tab.py   Covert-channel GUI module (currently empty)
    │   ├── widgets/
    │   │   ├── __init__.py
    │   │   ├── top_bar.py          Branding, search, refresh, and window controls
    │   │   └── status_bar.py       CPU/memory/disk/process-count status display
    │   └── views/
    │       ├── __init__.py
    │       ├── processes_view.py   Process table, filtering, details, actions, CSV
    │       ├── process_tree_view.py Process tree view and direct psutil collection
    │       ├── network_view.py     Network interfaces and connections
    │       ├── graphs_view.py      CPU/memory/disk/network histories and graph widgets
    │       ├── history_view.py     In-memory search and process-action history
    │       ├── covert_channel_view.py Covert-cluster table
    │       └── placeholder_view.py Placeholder tab component
    ├── sensors/
    │   ├── __init__.py
    │   ├── sensor.bt              bpftrace chmod/exec event program
    │   ├── collector.py           Sensor collector module (currently empty)
    │   ├── detector.py            PermissionChannelDetector and rolling event window
    │   └── sensor_worker.py       QThread launching bpftrace, detecting, and tiering
    ├── agent/
    │   ├── __init__.py
    │   └── agent_client.py        Anthropic client and cluster-tier classification
    ├── assets/icons/
    │   ├── ELPM-preview.png        Application preview icon
    │   ├── ELPM.png                Application icon
    │   └── com.theoffsecdesk.ELPM.yaml Flatpak icon manifest
    ├── wheels/
    │   ├── psutil-7.1.0-cp36-abi3-manylinux_2_12_x86_64.manylinux2010_x86_64.manylinux_2_17_x86_64.manylinux2014_x86_64.whl
    │   ├── pyqt6-6.9.1-cp39-abi3-manylinux_2_28_x86_64.whl
    │   ├── pyqt6_qt6-6.9.2-py3-none-manylinux_2_28_x86_64.whl
    │   └── pyqt6_sip-13.10.2-cp311-cp311-manylinux_2_5_x86_64.manylinux1_x86_64.whl
    ├── build/, build-dir/, dist/   Existing generated packaging artifacts
    ├── styles/globals.css          Existing global CSS
    ├── index.css                   Existing CSS entry
    ├── guidelines/Guidelines.md    Project guidelines
    └── *.md                        Project, usage, release, feature, and troubleshooting
                                    documentation (listed below)
```

Documentation files: `ARCHITECTURE.md`, `BUTTON_COLORS.md`, `CHANGELOG.md`,
`CHECKLIST.md`, `CROSSPLATFORM.md`, `FAQ.md`, `FEATURES.md`, `INDEX.md`,
`INSTALL.md`, `PROJECT_STRUCTURE.md`, `QUICK_START.md`, `README_PYQT.md`,
`README_SUMMARY.md`, `REAL_TIME_MONITORING.md`, `START_HERE.md`, and
`TROUBLESHOOTING.md`.

The repository also contains generated Flatpak caches, Python bytecode, and a
virtual environment; they are build/runtime artifacts, not application modules.

## Existing tab data sources and refresh

| Tab | Data source and shape | Refresh trigger / interval |
| --- | --- | --- |
| Processes | `models.process_model.get_real_processes()` returns `List[ProcessModel]`; each model contains PID, user, CPU/memory percentages, VSZ/RSS bytes, status, threads, command, PPID, created time, CPU times, cwd, open-file/network-connection counts, and nice value. | Initial refresh plus `QTimer` every 2 seconds. Main-window search calls `set_search_text`; filters/sorts are applied in `ProcessesView`. |
| Process Tree | `psutil.process_iter(["pid", "ppid", "name", "cpu_percent", "memory_percent", "status", "username"])`; rows are dictionaries keyed by PID, then parent/child `QTreeWidgetItem`s are assembled in the view. | Initial population, search and thread-checkbox changes, refresh button, and `QTimer` every 3 seconds. |
| Network | `psutil.net_io_counters(pernic=True)` supplies interface counters; `psutil.net_connections(kind="inet")` supplies PID, process, protocol, local/remote endpoint, and status. | Initial refresh, refresh button, and view `QTimer` every 5000 ms. |
| Graphs | `psutil.cpu_percent(interval=0.1)`, `virtual_memory()`, `disk_io_counters()`, and `net_io_counters()`. `GraphWidget.data_points` is a `deque(maxlen=60)`; disk/network values are per-refresh counter deltas. | `MainWindow` `QTimer` every 2000 ms; graph histories are stored inside `GraphsView`. |
| Activity History | `HistoryView.search_history` and `action_history` lists mirror the visible `QListWidget`s; newest entries appear at the top and each list is capped at 100. | Event-driven. Search is recorded by `MainWindow.on_search_changed` for each non-empty keystroke; actions are recorded by signal/nice handlers. |
| Covert Channel | `SensorWorker` reads bpftrace JSON events, sends chmod events to `PermissionChannelDetector`, and adds `tier` from `classify_cluster`. Detector output contains `path`, `event_count`, `exec_bit_oscillations`, `distinct_pids`, `window`, and `raw_events`. The current table columns are Path, Event count, Exec-bit oscillations, Distinct PIDs, Tier. | A `QThread` starts with the main window; rows are appended when a cluster passes the detector. No refresh timer or explicit running/limited/failed status is exposed. |

The GUI's `Graphs` tab is represented by the TUI's `System` tab. It shows
current CPU, memory, disk-I/O, and network-I/O values; the GUI's 60-sample graph
history and average/minimum/maximum summaries remain UI-owned and are not
available in the TUI.

## Qt entanglement and likely extraction boundaries

- `gui/main_window.py:7, 135-170`: Qt imports, widget/signal wiring, status and
  graph `QTimer`s (1 s and 2 s), sensor worker construction, search recording,
  and manual refresh.
- `gui/views/processes_view.py:1-850`: the whole widget is Qt-bound. The 2 s
  timer is initialized near line 36; filters/sorting are around lines 167-193;
  table item construction is around lines 195-294; signal handling is around
  lines 463-545; nice changes around 547-608; CSV dialog/export around
  610-660; details rendering around 687-850. Process collection itself is
  already delegated to the UI-free model module.
- `gui/views/process_tree_view.py:6, 32-33, 256-330`: Qt timer and controls;
  `populate_process_tree` does its own psutil collection, filtering and tree
  construction rather than using `models.process_model.build_process_tree`.
- `gui/views/network_view.py:1-245`: Qt tables/items and a 5000 ms timer wrap
  direct psutil interface/connection collection and formatting.
- `gui/views/graphs_view.py:1-290`: Qt painting/widgets and direct psutil
  sampling; its 60-value deques are UI-owned.
- `gui/views/history_view.py:6-190`: Qt list widgets own display and the
  in-memory search/action histories; `add_search_entry`, `add_action_entry`,
  and `clear_history` are methods on the widget.
- `gui/widgets/status_bar.py:6-99`: Qt labels; `update_stats` samples psutil
  directly.
- `gui/widgets/top_bar.py:6-120`: Qt signals; `QLineEdit.textChanged` emits
  each keystroke.
- `gui/views/covert_channel_view.py:5-35`: Qt table/item construction only.
- `sensors/sensor_worker.py:9-61`: `QThread` and `pyqtSignal` are coupled to
  event collection and detection.
- `gui/views/history_view.py` imports `pyqtSignal` but does not use it.
- No `QSettings` use was found.

## Colors

Unique palette colors defined by `gui/styles.py`:

| Role | Hex |
| --- | --- |
| Main/dark background | `#1a1a1a` |
| Panel/button background | `#2d2d2d` |
| Alternate row background | `#1e1e1e` |
| Borders/grid/separators | `#3a3a3a` |
| Hover surfaces | `#4a4a4a` |
| Primary cyan | `#00d4ff` |
| Primary text | `#e0e0e0` |
| Secondary text | `#a0a0a0` |
| Green | `#51cf66` |
| Yellow | `#ffd93d` |
| Red | `#ff6b6b` |
| Light cyan | `#4ecdc4` |

Additional process-view accents include root `#ff6347`, orange `#ffa500`, and
purple `#7c3aed`.

Signal button colors from `BUTTON_COLORS.md`:

| Signal | Normal | Hover | Pressed | Text |
| --- | --- | --- | --- | --- |
| SIGTERM (15) | `#283618` | `#344a1f` | `#1f2914` | white |
| SIGKILL (9) | `#F71735` | `#ff2547` | `#d10f28` | white |
| SIGSTOP (19) | `#F3CA40` | `#ffd954` | `#d9b52c` | `#1a1a1a` |
| SIGCONT (18) | `#090446` | `#0d0662` | `#060330` | white |

## Process actions and error handling

- Signal actions are in `ProcessesView.send_signal`. It calls `os.kill(pid,
  signal)` after a confirmation dialog. On `PermissionError`, it offers a
  second dialog to run `sudo kill -<signal> <pid>` with a 30-second timeout.
  Success is an information dialog and a history entry; failed sudo,
  `ProcessLookupError`, and other exceptions use critical dialogs and log
  failures where handled.
- The current GUI confirms all signal requests, not only SIGKILL. SIGTERM is
  15, SIGKILL 9, SIGSTOP 19, and SIGCONT 18.
- `ProcessesView.change_priority` obtains a process with `psutil.Process(pid)`,
  reads `nice()`, prompts for an integer in `[-20, 19]`, and calls `proc.nice`.
  Permission failure is reported as “Cannot change process priority. Try
  running as root or with sudo.” Other failures are shown in a critical dialog.
- `ProcessesView.export_csv` asks for a filename and writes the currently
  filtered process list with the GUI’s ten columns and `format_bytes` output.
- Process collection handles common `NoSuchProcess`, `AccessDenied`, and
  `ZombieProcess` cases in `get_process_info`; actions separately handle
  `ProcessLookupError` and `PermissionError`.

## Sensor/eBPF and covert rows

`MainWindow.setup_timers` constructs `SensorWorker` and starts it. Its
`run()` starts `sudo bpftrace sensors/sensor.bt`, parses stdout as JSON, emits
raw events, and sends chmod events through `PermissionChannelDetector`. The
detector uses a rolling 10-second window and a frequency threshold of 5; it
returns a cluster when exec-bit changes reach at least half the threshold.
`classify_cluster` calls the Anthropic API and attaches a tier. The current GUI
has no readable sensor state; `SensorWorker` does not expose running, limited,
or failed status. The GUI rows are appended with path, count, exec-bit
oscillations, distinct PIDs, and tier label; full detector results also carry
the window and raw event tuples.

## Search and action history

Search input flows from `TopBar.search_input.textChanged` to
`MainWindow.on_search_changed`, which filters processes and calls
`HistoryView.add_search_entry` for every non-empty query. The history method
formats a timestamped entry, inserts it into the widget and list, and trims
the list at 100. Signal and nice handlers use `add_action_entry` with success
or failure status. `clear_history` empties both widgets and backing lists.

## Baseline checks

The shell did not have `python` on `PATH`; running the exact requested commands
as `python test_imports.py` and `python diagnose.py` therefore returned
`/bin/bash: python: command not found`. The project interpreter was used from
`src/` instead: `../venv/bin/python test_imports.py` and
`../venv/bin/python diagnose.py`. It is Python 3.14.4 (not 3.13).

Import checker output:

```text
Testing imports...
✓ PyQt6.QtWidgets
✓ PyQt6.QtCore
✓ PyQt6.QtGui
✗ gui.main_window: No module named 'anthropic'
✓ psutil
✓ models.process_model

All imports successful! Ready to run elpm_main.py
```

The script reports success despite the failed `gui.main_window` import. The
main-window import currently reaches `sensors.sensor_worker` and then
`agent.agent_client`, where `anthropic` is unavailable.

Diagnostics output (the `sys.prefix` warnings precede it):

```text
============================================================
  ELPM System Diagnostics
============================================================
Running comprehensive system check...

============================================================
  Python Environment
============================================================
✓ Python Version: 3.14.4
✓ Platform: Linux 7.0.0-48-generic
✓ Architecture: x86_64
✓ Python Executable: <checkout>/venv/bin/python

============================================================
  PyQt6 Installation
============================================================
✓ PyQt6 Core: v6.11.0
✓ PyQt6 Widgets
✓ PyQt6 GUI

============================================================
  File Structure
============================================================
✓ elpm_main.py
✓ models/__init__.py
✓ models/process_model.py
✓ gui/__init__.py
✓ gui/main_window.py
✓ gui/styles.py
✓ gui/views/__init__.py
✓ gui/views/processes_view.py
✓ gui/views/graphs_view.py
✓ gui/views/placeholder_view.py
✓ gui/widgets/__init__.py
✓ gui/widgets/top_bar.py
✓ gui/widgets/status_bar.py

============================================================
  Module Imports
============================================================
✓ Process Model: 503 sample processes
✓ Styles: 5529 characters
✓ Top Bar Widget
✓ Status Bar Widget
✓ Processes View
✓ Graphs View
✓ Placeholder View

============================================================
  Environment
============================================================
✓ PYTHONPATH: Not set
✓ QT_ACCESSIBILITY: 1
✓ QT_IM_MODULES: wayland;ibus
✓ QT_IM_MODULE: ibus

============================================================
  Installed Packages
============================================================
  PyQt6     6.11.0
  PyQt6-Qt6 6.11.1
  PyQt6_sip 13.12.0

============================================================
  System Resources
============================================================
✓ Max Open Files: 524288 / 524288

============================================================
  Working Directory
============================================================
✓ Current Directory: <checkout>/src
✓ In Correct Directory

============================================================
  Diagnostic Summary
============================================================
✅ All checks passed! ELPM should run correctly.

To start ELPM, run:
  python elpm_main.py
```

The interpreter also prints a `sys.prefix`/`sys.exec_prefix` warning because
the virtual environment is invoked through `src/../venv`.

## Phase 2 extraction and equivalence

The `elpm.core` package contains only Python/psutil logic and has no PyQt6 or
Textual imports. `models/process_model.py` remains in place because it was
already UI-independent.

### Recorded Qt-boundary substitutions

Sensor worker (`sensors/sensor_worker.py` → `elpm/core/sensor.py`):

| Before | After |
| --- | --- |
| `if not self._running: break` | `if self.stop_event.is_set(): break` |
| `self.raw_event.emit(event)` | `self.raw_event_callback(event)` |
| `tier = classify_cluster(result)` | `tier = self.classifier(result)` |
| `self.cluster_flagged.emit(result)` | `self.cluster_flagged_callback(result)` |
| `self._running = True` / `self._running = False` | `self.stop_event = threading.Event()` / `self.stop_event.set()` |

`SensorWorker(QThread)` retains the same `raw_event` and `cluster_flagged`
signals and payloads. Its `run()` delegates to `SensorCore.run()`; its `stop()`
sets the core event and retains `quit()`/`wait()` in the Qt adapter. The
`Popen` arguments, JSON parsing, event order, detector calls, and debug output
remain in the same order. The classifier import is guarded only at its import
site; `AGENT_AVAILABLE` exposes whether that import succeeded.

Process actions (`gui/views/processes_view.py` → `elpm/core/process_actions.py`):

| Original Qt boundary | Core replacement / GUI handling |
| --- | --- |
| `QMessageBox.warning(..., "No Selection", ...)` | `OperationResult("warning", ...)`; GUI still calls `QMessageBox.warning`. |
| Confirmation `QMessageBox.question(...)` | `signal_confirmation(...)` returns the same title/message; GUI still displays and handles the answer. |
| Signal success/error `QMessageBox` calls | `send_signal(...)` returns the same message text, history entry, success state, and refresh flag; GUI displays it and retains the 500 ms `QTimer.singleShot`. |
| Permission dialog | Core returns status `permission` and the existing prompt text; GUI asks and then calls `send_signal_with_sudo(...)` only on Yes. |
| `QInputDialog.getInt(...)` | `get_priority_context(...)` and `priority_prompt(...)` supply the same process, current nice value, and prompt text; GUI still owns the dialog and its `-20..19` range. |
| `proc.nice(...)` and success/error message construction | `change_priority(...)` returns the same dialog text and history entry; GUI displays it and retains the 500 ms refresh. |
| `QFileDialog.getSaveFileName(...)` | Remains in the GUI. The existing CSV writer body and row order move to `export_processes_csv(...)`; success/error message text is returned for the GUI to display. |

Exact before/after excerpts for the Qt boundary:

```python
# Before: process-view dialog text and action lived together.
os.kill(pid, signal)
QMessageBox.information(self, "Success", f"{signal_name} sent to PID {pid}")

# After: core performs the same operation and returns the same text.
os.kill(pid, signal_number)
return OperationResult("success", "Success", f"{signal_name} sent to PID {pid}", ...)

# Before: a Qt prompt controlled the sudo fallback.
reply = QMessageBox.question(self, "Permission Required", prompt, buttons)

# After: core reports the prompt; GUI asks and then calls the core fallback.
return OperationResult("permission", "Permission Required", prompt)
result = send_signal_with_sudo(process, signal, signal_name)

# Before: the GUI dialog supplied the current priority prompt.
new_nice, ok = QInputDialog.getInt(self, "Change Priority", prompt, current_nice, -20, 19, 1)

# After: core provides the same prompt and psutil context; Qt still owns input.
context, result = get_priority_context(process)
new_nice, ok = QInputDialog.getInt(self, "Change Priority", priority_prompt(context), ...)

# Before: the GUI owned both CSV writing and its result dialog.
with open(filename, "w", newline="") as f:
    writer = csv.writer(f)

# After: the same writer block is in core; the GUI still owns filename selection.
result = export_processes_csv(self.filtered_processes, filename)
```

Details (`gui/views/processes_view.py` → `elpm/core/process_details.py`):

| Before | After |
| --- | --- |
| `self.add_section_header("Process Information", "#00d4ff")` and following Qt row/progress/widget construction | `build_process_details(process)` returns ordered sections and `DetailRow`, `DetailProgress`, and `DetailText` values; the GUI renderer creates the same widgets. |
| `self.get_cpu_color(...)` / `self.get_status_color(...)` | The unchanged color-function bodies live in core and are imported by the GUI. |

The detail-rendering substitution is:

```python
# Before
self.add_section_header("Process Information", "#00d4ff")
self.add_detail_row("PID:", str(p.pid), mono_font)

# After
for section in build_process_details(self.selected_process):
    self.add_section_header(section.title, section.color)
    for item in section.items:
        ...
```

Section order, strings, values, colors, progress values/styles, and label styles
are compared between the baseline GUI renderer and the extracted renderer by
`tools/verify_core.py`.

Phase 2 files:

- Added `src/elpm/__init__.py`, `src/elpm/core/__init__.py`,
  `src/elpm/core/process_actions.py`, `src/elpm/core/process_details.py`, and
  `src/elpm/core/sensor.py` for UI-independent operations, detail data, colors,
  and sensor processing.
- Added `src/elpm/core/network.py`, `src/elpm/core/process_tree.py`, and
  `src/elpm/core/activity.py` so the TUI and GUI share the same network
  collection/formatting, process-tree building, and history recording.
- Added `tools/verify_core.py` to compare baseline and extracted behavior.
- Modified `src/sensors/sensor_worker.py` into a Qt signal/thread adapter.
- Modified `src/gui/views/processes_view.py` to render core details and display
  core action results.
- Modified `src/gui/views/network_view.py`, `src/gui/views/process_tree_view.py`,
  and `src/gui/views/history_view.py` to delegate data/recording logic to core
  while retaining Qt table, tree, list, and timer behavior.
- Modified `src/requirements.txt` to include the already-used Anthropic client.

Additional shared-logic boundary substitutions:

| Before | After |
| --- | --- |
| `psutil.net_io_counters(pernic=True)` and per-interface formatting inside `NetworkView.update_interfaces` | `get_network_interfaces()` returns the same ordered cell values; Qt inserts the table items. |
| `psutil.net_connections(kind='inet')`, process-name lookup, endpoint/protocol formatting inside `NetworkView.update_connections` | `get_network_connections()` returns the same ordered rows; Qt inserts the table items. |
| `psutil.process_iter([...])` plus filtering/parent-child linkage inside `ProcessTreeView.populate_process_tree` | `collect_process_tree(search_text)` returns the same filtered records as a PID/name/CPU/MEM/status/user hierarchy; Qt builds its tree items. |
| Timestamp, icon, entry construction, and backing-list updates inside `HistoryView.add_search_entry` / `add_action_entry` | `record_search_entry(...)` / `record_action_entry(...)` return the same entry strings and mutate the existing backing lists; Qt creates/inserts/removes list items. |
| `self.search_history.clear()` / `self.action_history.clear()` in the widget | `clear_activity_history(...)` clears those same lists; the widget still clears its Qt lists. |

`verify_core.py` additionally compares legacy/current network table rows, tree
hierarchy/search output, and 102-entry history trimming/list contents using
mocked psutil data and a fixed timestamp. It passes with:

```text
Core equivalence and GUI tab checks passed.
```

### Verification evidence

`tools/verify_core.py` loads the old process view and sensor worker directly
from baseline commit `de8f683`, then compares their behavior with the extracted
core using fake process handles, mocked signal/subprocess calls, and fixed
bpftrace JSON input. It checks:

- signal success, permission-denied and missing-process messages/history;
- nice success, permission-denied and missing-process messages/history;
- identical old/new CSV bytes and export success/failure messages;
- identical details widget text, styles, and progress bars;
- identical ordered raw/cluster event callbacks from the legacy worker and
  `SensorCore`.

The script also creates the GUI with the sensor thread's `start()` patched out,
then exercises each of its six tabs offscreen. The patch prevents this
verification from launching privileged `sudo bpftrace`; it does not verify a
live eBPF sensor session or visual rendering on a desktop display.

Recorded run result:

```text
🔍 Checking icon path: src/assets/icons/ELPM-preview.png
Icon exists: True
Core equivalence and GUI tab checks passed.
```

After adding `anthropic` to `requirements.txt` and installing it in the project
venv, `test_imports.py` passed. `diagnose.py` passed and reported Python 3.14.4.
The installed Anthropic package is 2.22.0. No agent API request was made.

PyPI metadata identifies Textual 8.2.8 as the latest stable release and
declares `Requires-Python: >=3.9,<4.0`; its classifiers include Python 3.14.
This satisfies the project's current Python 3.14.4 runtime and the documented
Python 3.9+ minimum. Source: https://pypi.org/pypi/textual/json

## Phase 3 TUI and CLI

The TUI is the default entry point. `elpm_main.py --gui` lazily imports and
starts the original PyQt6 application; `--interval`, `--ascii`, and `--version`
are available on the command line. The standard requirements now cover the
TUI/core, while `requirements-gui.txt` adds PyQt6 for the desktop option.
Both launchers install the matching requirement set, and the desktop entry
opens a terminal.

The Textual app includes all six original tabs. It refreshes only the active
data tab, collects psutil data and executes actions off the UI thread, updates
process rows incrementally by PID, and retains cursor selection when rows
change. Process actions use shared core message text; confirmation, priority,
details, and CSV-path screens remain in the frontend.

`tools/verify_tui.py` uses `App.run_test()` and Pilot at normal and narrow
terminal sizes. It exercises worker-thread collection, process sorting/filtering
and row/cursor updates, tree expansion/collapse, network/system tabs, signal
confirmation/cancellation, action worker dispatch, and ASCII details modal
rendering within terminal bounds. `tools/verify_core.py` continues to provide
baseline equivalence checks and offscreen GUI tab checks.

The CLI reports `ELPM 1.1.0`; its positive-interval parser rejects zero,
non-numeric, and non-finite values. With imports of both PyQt6 and Anthropic
blocked, the Textual app still mounted and displayed `agent: off`.

### Observations and remaining verification

- `src/test_imports.py` remains unchanged as requested. It still prints
  “All imports successful” after a failed import; do not treat that final line
  as proof that every import worked.
- The TUI system tab shows current values only. GUI-owned graph history is not
  being reconstructed or changed.
- Automated checks do not start privileged `sudo bpftrace` or make Anthropic
  API requests. Live sensor authorization/classification and interactive GUI
  rendering therefore remain unverified.
- `SensorCore.stop()` sets its event, and the TUI joins its daemon worker for
  up to one second on shutdown. As in the original worker, the event is checked
  while reading bpftrace output; if the child is idle and emits no line, prompt
  subprocess termination is not proven by this test run.
- No 10-minute memory/leak test, CPU/RSS comparison, SSH/PTY, or cross-terminal
  matrix has been run.
