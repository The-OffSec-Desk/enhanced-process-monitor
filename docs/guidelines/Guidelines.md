# Desktop Launcher Notes

> **Legacy GUI-only reference.** ELPM's current installer creates desktop
> integration when available. Use the [current installation guide](../INSTALL.md).

For the optional PyQt6 interface, install with `./install.sh --with-gui` and
launch with `elpm --gui`. From a checkout, use `./run_elpm.sh --gui`.

The installer owns the desktop entry and icon it creates. Avoid copying a
desktop file with a machine-specific `Exec` path; use the launcher path
reported by the installer if creating a custom entry is necessary.
