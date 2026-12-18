# Troubleshooting

## The command is not found after installation

The installer puts the launcher in `~/.local/bin`. Add that directory to
`PATH`, or run the full launcher path shown in the installation summary.

## Python or virtual-environment support is missing

ELPM requires Python 3.9 or newer and Python's `venv`/`ensurepip` support.
Check with:

```bash
python3 --version
python3 -m venv --help
```

If the installer reports a missing system prerequisite, it prints the package
manager command for the detected distribution. Review it before running it.

## Dependency installation fails

- Confirm network access to the configured Python package index.
- For a checkout, rerun `./run_elpm.sh`; it rebuilds a missing or stale
  environment.
- For a managed installation, rerun `./install.sh` from the checkout.
- Avoid installing into system Python; use the installer, pipx, or a virtual
  environment.

## The terminal interface does not start

After launching the checkout runner once, run
`(cd src && ../.venv/bin/python diagnose.py)` from the repository root. Check
that the `elpm` command points to the environment where ELPM was installed. If
the terminal is unusually narrow, resize it and try again.

## The optional GUI cannot import PyQt6

Install the GUI dependencies and explicitly request the desktop interface:

```bash
./install.sh --with-gui
./run_elpm.sh --gui
```

For a pipx installation, reinstall with the GUI extra:
`pipx install --force '.[gui]'`.

## Sensor collection is unavailable

Live sensor collection requires `bpftrace` and permission to authorize the
existing `sudo bpftrace` command. ELPM itself should not be run as root. If
`bpftrace` is missing, review the installer-provided package command or use
`./install.sh --with-ebpf`. The other monitoring tabs do not require the
sensor.

## The agent reports as unavailable

The Anthropic-backed agent is optional and omitted from the default lock.
Install the `agent` extra in the relevant environment and configure
`ANTHROPIC_API_KEY`. Do not paste the key into issue reports or logs.

## Uninstall says no manifest was found

The manifest is stored under the install prefix. Run the uninstaller from the
same release checkout, and pass the original custom `--prefix` if one was
used. For a pipx installation, use `pipx uninstall elpm`.

For other questions, see the [FAQ](FAQ.md) or [installation guide](INSTALL.md).
