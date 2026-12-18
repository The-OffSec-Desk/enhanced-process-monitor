# Install ELPM

ELPM 2.0 targets Linux and requires Python 3.9 or newer. The Textual terminal
UI is installed by default. The PyQt6 desktop GUI is optional.

## Recommended: install from a checkout

```bash
git clone https://github.com/The-OffSec-Desk/enhanced-process-monitor.git
cd enhanced-process-monitor
./install.sh
```

The installer creates an isolated environment under
`~/.local/share/elpm`, installs the `elpm` launcher under `~/.local/bin`, and
adds desktop integration when available. It runs ELPM as the current user; it
does not launch the application as root.

Useful options:

```bash
./install.sh --dry-run       # Print the plan without changing files
./install.sh --with-gui      # Also install the optional PyQt6 interface
./install.sh --with-ebpf     # Offer to install bpftrace if it is missing
./install.sh --no-sudo       # Do not install system packages; print commands
./install.sh --no-desktop    # Skip desktop entries and icon integration
```

If a prerequisite is missing, the installer requests confirmation before
installing system packages. `--no-sudo` skips that step and prints the exact
package-manager command instead. `--yes` pre-confirms package installation;
the system package manager may still request administrator authentication.

After installation, run:

```bash
elpm
elpm --version
```

If `~/.local/bin` is not on `PATH`, add it using the line printed by the
installer or launch the command by its full path.

## Run from a checkout

The root launcher creates and maintains a project-local `.venv` and installs
the default hash-locked dependencies on first use:

```bash
./run_elpm.sh
```

Pass application options after the launcher:

```bash
./run_elpm.sh --interval 1.5
./run_elpm.sh --gui
```

## Install with pipx

With Python 3.9+ and pipx installed:

```bash
pipx install .
```

To include the optional desktop GUI:

```bash
pipx install '.[gui]'
```

## Manual virtual-environment setup

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/elpm
```

For the optional GUI, install its separately locked dependencies and select
the GUI explicitly:

```bash
.venv/bin/python -m pip install --require-hashes -r requirements-gui.lock
.venv/bin/elpm --gui
```

## Sensor and optional agent

The monitor's process and system views work without the eBPF sensor. Live
sensor collection requires `bpftrace` and authorization for the existing
`sudo bpftrace` invocation. ELPM itself should be run as the normal user.

The Anthropic-backed agent is optional and is not included in the default
dependency lock. It requires the `agent` extra and `ANTHROPIC_API_KEY`; without
the optional dependency, the monitor remains usable and reports the agent as
unavailable.

## Uninstall

From the cloned repository, run:

```bash
./uninstall.sh
```

The uninstaller uses the install manifest to remove ELPM-managed files and
leaves unrelated files and non-empty user directories in place. If the
installation used custom paths, pass the same `--prefix` and `--bin-dir`
values. Use `--help` to see all options.

To remove a pipx installation instead:

```bash
pipx uninstall elpm
```
