# Frequently Asked Questions

## Which interface starts by default?

The default is the Textual terminal UI. The PyQt6 desktop GUI is optional and
starts only when selected with `--gui`.

## Which operating systems are supported?

ELPM 2.0's supported installation and sensor workflow targets Linux. The
older cross-platform and Windows launcher documentation is retained under
[`gui/`](gui/) as historical reference, not as a statement of current support.

## Does ELPM need root?

No. Run ELPM as your regular user. The existing eBPF sensor separately
invokes `sudo bpftrace` and may request authorization. Process actions are
explicit and confirmed in the interface.

## Does ELPM work without bpftrace?

Yes. The sensor-dependent Covert Channel data is unavailable, but the
remaining monitoring tabs can still be used.

## Is PyQt6 required?

No. The default TUI does not require PyQt6. Install the optional GUI with
`./install.sh --with-gui`, or use the `gui` package extra.

## Why does the agent show as unavailable?

The Anthropic-backed agent is optional and is not part of the default
dependency lock. It needs the `agent` extra and `ANTHROPIC_API_KEY`.

## Where are process details and historical graphs?

The TUI shows process details in its Processes view and current system metrics
in the System tab. Historical graph traces remain in the optional PyQt6 GUI.

## How do I remove ELPM?

For the installer, run `./uninstall.sh` from the source checkout. For pipx,
run `pipx uninstall elpm`. See [Installation](INSTALL.md) for custom paths.

## Where can I find more help?

Start with [Quick Start](QUICK_START.md), then see
[Troubleshooting](TROUBLESHOOTING.md). The complete list is in the
[documentation index](INDEX.md).
