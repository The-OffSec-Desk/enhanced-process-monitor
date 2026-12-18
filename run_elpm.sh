#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
VENV_DIR="$ROOT_DIR/.venv"
PYTHON_BIN=""
GUI_MODE=0

print_venv_prerequisite() {
    local distro_id=""
    local distro_like=""
    if [[ -r /etc/os-release ]]; then
        distro_id="$(sed -n 's/^ID=//p' /etc/os-release | head -n 1 | tr -d '"')"
        distro_like="$(sed -n 's/^ID_LIKE=//p' /etc/os-release | head -n 1 | tr -d '"')"
    fi
    case " $distro_id $distro_like " in
        *" ubuntu "*|*" debian "*)
            printf 'Ubuntu/Debian: sudo apt-get install python3-venv python3-pip\n' >&2
            ;;
        *" fedora "*|*" almalinux "*|*" rocky "*|*" rhel "*)
            printf 'Fedora/AlmaLinux/Rocky: sudo dnf install python3 python3-pip\n' >&2
            ;;
        *" arch "*|*" manjaro "*)
            printf 'Arch: sudo pacman -S python python-pip\n' >&2
            ;;
        *opensuse*|*suse*)
            printf 'openSUSE: sudo zypper install python3-virtualenv python3-pip\n' >&2
            ;;
        *)
            printf 'Install Python venv and pip support with your distro package manager.\n' >&2
            ;;
    esac
}

print_python_prerequisite() {
    local distro_id=""
    local distro_like=""
    if [[ -r /etc/os-release ]]; then
        distro_id="$(sed -n 's/^ID=//p' /etc/os-release | head -n 1 | tr -d '"')"
        distro_like="$(sed -n 's/^ID_LIKE=//p' /etc/os-release | head -n 1 | tr -d '"')"
    fi
    case " $distro_id $distro_like " in
        *" ubuntu "*|*" debian "*)
            printf 'Ubuntu/Debian: sudo apt-get install python3 python3-venv python3-pip\n' >&2
            ;;
        *" fedora "*|*" almalinux "*|*" rocky "*|*" rhel "*)
            printf 'Fedora/AlmaLinux/Rocky: sudo dnf install python3 python3-pip\n' >&2
            ;;
        *" arch "*|*" manjaro "*)
            printf 'Arch: sudo pacman -S python python-pip\n' >&2
            ;;
        *opensuse*|*suse*)
            printf 'openSUSE: sudo zypper install python3 python3-virtualenv python3-pip\n' >&2
            ;;
        *)
            printf 'Install Python 3.9+ and Python venv support with your distro package manager.\n' >&2
            ;;
    esac
}

for argument in "$@"; do
    if [[ "$argument" == "--gui" ]]; then
        GUI_MODE=1
    fi
done

if (( GUI_MODE )); then
    LOCK_FILE="$ROOT_DIR/requirements-gui.lock"
else
    LOCK_FILE="$ROOT_DIR/requirements.lock"
fi

for candidate in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9; do
    if command -v "$candidate" >/dev/null 2>&1 &&
        "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
        PYTHON_BIN="$(command -v "$candidate")"
        break
    fi
done

if [[ -z "$PYTHON_BIN" ]]; then
    printf 'FAIL: Python 3.9 or newer was not found.\n' >&2
    print_python_prerequisite
    exit 1
fi

if [[ ! -f "$LOCK_FILE" ]]; then
    printf 'FAIL: required hash lockfile not found: %s\n' "$LOCK_FILE" >&2
    exit 1
fi

LOCK_HASH="$("$PYTHON_BIN" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$LOCK_FILE")"
ROOT_STAMP="$VENV_DIR/.elpm-root"
LOCK_STAMP="$VENV_DIR/.elpm-lock-sha256"
VENV_VALID=1

if [[ ! -x "$VENV_DIR/bin/python" || ! -f "$VENV_DIR/pyvenv.cfg" || ! -f "$VENV_DIR/bin/activate" ]]; then
    VENV_VALID=0
else
    VENV_PREFIX="$("$VENV_DIR/bin/python" -c 'import pathlib,sys; print(pathlib.Path(sys.prefix).resolve())' 2>/dev/null || true)"
    if [[ "$VENV_PREFIX" != "$VENV_DIR" ]] ||
        ! grep -Fq "$VENV_DIR" "$VENV_DIR/bin/activate" ||
        [[ ! -f "$ROOT_STAMP" ]] ||
        [[ "$(cat "$ROOT_STAMP")" != "$ROOT_DIR" ]]; then
        VENV_VALID=0
    elif ! PYTHONPATH="$ROOT_DIR/src${PYTHONPATH:+:$PYTHONPATH}" "$VENV_DIR/bin/python" -c \
        'import psutil, rich, textual; from elpm.tui.app import ELPMApp' >/dev/null 2>&1; then
        VENV_VALID=0
    elif (( GUI_MODE )) && ! "$VENV_DIR/bin/python" -c 'import PyQt6' >/dev/null 2>&1; then
        VENV_VALID=0
    fi
fi

if (( ! VENV_VALID )); then
    printf 'WARN: missing, moved, stale, or broken virtual environment; rebuilding %s\n' "$VENV_DIR"
    if ! "$PYTHON_BIN" -m venv --help >/dev/null 2>&1 ||
        ! "$PYTHON_BIN" -m ensurepip --version >/dev/null 2>&1; then
        printf 'FAIL: Python venv/ensurepip support is unavailable.\n' >&2
        print_venv_prerequisite
        exit 1
    fi

    rm -rf -- "$VENV_DIR"
    VENV_BOOTSTRAP_HOME="$(mktemp -d "$ROOT_DIR/.elpm-runner-home.XXXXXX")"
    if ! HOME="$VENV_BOOTSTRAP_HOME" "$PYTHON_BIN" -m venv "$VENV_DIR"; then
        rm -rf -- "$VENV_BOOTSTRAP_HOME"
        printf 'FAIL: could not create %s; install the distro venv package shown above.\n' "$VENV_DIR" >&2
        print_venv_prerequisite
        exit 1
    fi
    rm -rf -- "$VENV_BOOTSTRAP_HOME"
    printf 'OK: created virtual environment with %s\n' "$VENV_DIR/bin/python"
fi

INSTALLED_LOCK_HASH=""
if [[ -f "$LOCK_STAMP" ]]; then
    INSTALLED_LOCK_HASH="$(cat "$LOCK_STAMP")"
fi

if [[ "$INSTALLED_LOCK_HASH" != "$LOCK_HASH" ]]; then
    printf 'Installing locked dependencies with %s\n' "$VENV_DIR/bin/python"
    if ! "$VENV_DIR/bin/python" -m pip install --no-cache-dir --upgrade --require-hashes -r "$LOCK_FILE"; then
        printf 'FAIL: dependency installation failed; no system Python packages were changed.\n' >&2
        exit 1
    fi
else
    printf 'OK: requirements.lock is unchanged; skipping pip.\n'
fi

if ! PYTHONPATH="$ROOT_DIR/src${PYTHONPATH:+:$PYTHONPATH}" "$VENV_DIR/bin/python" -c \
    'import psutil, rich, textual; from elpm.tui.app import ELPMApp'; then
    printf 'FAIL: required TUI imports failed in %s\n' "$VENV_DIR" >&2
    exit 1
fi
if (( GUI_MODE )) && ! "$VENV_DIR/bin/python" -c 'import PyQt6'; then
    printf 'FAIL: PyQt6 is required for --gui; check requirements-gui.lock.\n' >&2
    exit 1
fi

printf '%s\n' "$ROOT_DIR" > "$ROOT_STAMP"
printf '%s\n' "$LOCK_HASH" > "$LOCK_STAMP"
printf 'OK: using interpreter %s\n' "$VENV_DIR/bin/python"

cd "$ROOT_DIR/src"
exec "$VENV_DIR/bin/python" "$ROOT_DIR/src/elpm_main.py" "$@"
