#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
HOME_DIR="${HOME:?HOME must be set}"
PREFIX="$HOME_DIR/.local/share/elpm"
BIN_DIR="$HOME_DIR/.local/bin"
DATA_HOME="${XDG_DATA_HOME:-$HOME_DIR/.local/share}"
YES=0
NO_SUDO=0
WITH_GUI=0
WITH_EBPF=0
NO_DESKTOP=0
DRY_RUN=0
ALLOW_ROOT=0
PYTHON_BIN=""
PKG_MANAGER=""
OS_ID=""
OS_LIKE=""
ARCH="$(uname -m)"
LOG_FILE="$HOME_DIR/.cache/elpm/install.log"
LOG_CREATED_BY_INSTALL=0
DESKTOP_CACHE_PREEXISTED=0
ICON_CACHE_PREEXISTED=0
PREFIX_PREEXISTED=0
PREFIX_BIN_PREEXISTED=0
BIN_DIR_PREEXISTED=0
DATA_HOME_PREEXISTED=0
APPLICATIONS_DIR_PREEXISTED=0
ICONS_DIR_PREEXISTED=0
HICOLOR_DIR_PREEXISTED=0
ICON_SIZE_DIR_PREEXISTED=0
ICON_APPS_DIR_PREEXISTED=0
LOCAL_DIR_PREEXISTED=0
CACHE_DIR_PREEXISTED=0
ELPM_CACHE_DIR_PREEXISTED=0
REMOVE_DESKTOP=0
PREFIX_CREATED=0
STAGE_DIR=""
TRANSACTION_ACTIVE=0
declare -a TARGETS=()
declare -a BACKUPS=()

usage() {
    cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --prefix DIR    Install application and venv under DIR
  --bin-dir DIR   Install the elpm launcher under DIR
  --yes           Pre-confirm requested system package installation
  --no-sudo       Skip system package installation and print exact commands
  --with-gui      Install the optional PyQt6 GUI dependency set
  --with-ebpf     Offer to install bpftrace when it is missing
  --no-desktop    Skip desktop entries and icon integration
  --dry-run       Print the plan without changing files
  --allow-root    Permit running the installer as root
  --help          Show this help
EOF
}

ok() {
    printf '[OK] %s\n' "$*"
}

warn() {
    printf '[WARN] %s\n' "$*"
}

fail() {
    printf '[FAIL] %s\n' "$*" >&2
    exit 1
}

resolve_path() {
    local path="$1"
    case "$path" in
        "~")
            printf '%s\n' "$HOME_DIR"
            ;;
        \~/*)
            printf '%s/%s\n' "$HOME_DIR" "${path#~/}"
            ;;
        /*)
            printf '%s\n' "$path"
            ;;
        *)
            printf '%s/%s\n' "$PWD" "$path"
            ;;
    esac
}

read_os_value() {
    local key="$1"
    local value=""
    if [[ -r /etc/os-release ]]; then
        value="$(sed -n "s/^${key}=//p" /etc/os-release | head -n 1)"
        value="${value#\"}"
        value="${value%\"}"
        value="${value#\'}"
        value="${value%\'}"
    fi
    printf '%s' "$value"
}

detect_package_manager() {
    OS_ID="$(read_os_value ID)"
    OS_LIKE="$(read_os_value ID_LIKE)"
    case " $OS_ID $OS_LIKE " in
        *" ubuntu "*|*" debian "*)
            PKG_MANAGER="apt"
            ;;
        *" fedora "*|*" rhel "*|*" centos "*|*" rocky "*|*" almalinux "*)
            if command -v dnf >/dev/null 2>&1; then
                PKG_MANAGER="dnf"
            else
                PKG_MANAGER="yum"
            fi
            ;;
        *" arch "*|*" manjaro "*)
            PKG_MANAGER="pacman"
            ;;
        *opensuse*|*suse*)
            PKG_MANAGER="zypper"
            ;;
        *)
            PKG_MANAGER=""
            ;;
    esac

    case "$PKG_MANAGER" in
        apt)
            command -v apt-get >/dev/null 2>&1 || PKG_MANAGER=""
            ;;
        dnf|yum|pacman|zypper)
            command -v "$PKG_MANAGER" >/dev/null 2>&1 || PKG_MANAGER=""
            ;;
    esac
}

package_command_text() {
    local packages="$*"
    case "$PKG_MANAGER" in
        apt) printf 'sudo apt-get install -y -- %s' "$packages" ;;
        dnf) printf 'sudo dnf install -y -- %s' "$packages" ;;
        yum) printf 'sudo yum install -y -- %s' "$packages" ;;
        pacman) printf 'sudo pacman -S --needed --noconfirm %s' "$packages" ;;
        zypper) printf 'sudo zypper --non-interactive install %s' "$packages" ;;
        *) printf 'Use your distro package manager to install: %s' "$packages" ;;
    esac
}

python_system_packages() {
    case "$PKG_MANAGER" in
        apt) printf '%s' 'python3 python3-venv python3-pip' ;;
        dnf|yum) printf '%s' 'python3 python3-pip' ;;
        pacman) printf '%s' 'python python-pip' ;;
        zypper) printf '%s' 'python3 python3-virtualenv python3-pip' ;;
        *) printf '%s' 'Python 3.9+, venv support, and pip' ;;
    esac
}

dir_preexisted() {
    if [[ -d "$1" ]]; then
        printf '1'
    else
        printf '0'
    fi
}

venv_system_packages() {
    case "$PKG_MANAGER" in
        apt) printf '%s' 'python3-venv python3-pip' ;;
        dnf|yum) printf '%s' 'python3 python3-pip' ;;
        pacman) printf '%s' 'python python-pip' ;;
        zypper) printf '%s' 'python3-virtualenv python3-pip' ;;
        *) printf '%s' 'the Python venv and pip packages for this distro' ;;
    esac
}

run_package_manager() {
    local packages=("$@")
    case "$PKG_MANAGER" in
        apt) sudo apt-get install -y -- "${packages[@]}" ;;
        dnf) sudo dnf install -y -- "${packages[@]}" ;;
        yum) sudo yum install -y -- "${packages[@]}" ;;
        pacman) sudo pacman -S --needed --noconfirm "${packages[@]}" ;;
        zypper) sudo zypper --non-interactive install "${packages[@]}" ;;
        *) return 1 ;;
    esac
}

install_system_packages() {
    local command_text
    local answer=""
    local packages=("$@")
    command_text="$(package_command_text "${packages[*]}")"

    if (( NO_SUDO )); then
        warn "System changes skipped (--no-sudo). Run: $command_text"
        return 1
    fi
    if (( ! YES )); then
        if [[ ! -t 0 ]]; then
            warn "No interactive confirmation is available. Run: $command_text"
            return 1
        fi
        printf 'Install system package(s) %s? [y/N] ' "${packages[*]}"
        read -r answer
        if [[ ! "$answer" =~ ^[Yy]([Ee][Ss])?$ ]]; then
            warn "System package installation declined. Run: $command_text"
            return 1
        fi
    else
        printf 'Confirmed by --yes. The package manager may still request your password.\n'
    fi

    if ! command -v sudo >/dev/null 2>&1; then
        warn "sudo is unavailable. Run: $command_text"
        return 1
    fi
    run_package_manager "${packages[@]}"
}

find_python() {
    local candidate
    for candidate in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
            PYTHON_BIN="$(command -v "$candidate")"
            return 0
        fi
    done
    return 1
}

venv_support_works() {
    local test_dir
    local result=1
    test_dir="$(mktemp -d)" || return 1
    mkdir -p -- "$test_dir/home"
    if HOME="$test_dir/home" "$PYTHON_BIN" -m venv "$test_dir/check" >/dev/null 2>&1 &&
        HOME="$test_dir/home" "$test_dir/check/bin/python" -m ensurepip --version >/dev/null 2>&1; then
        result=0
    fi
    rm -rf -- "$test_dir"
    return "$result"
}

target_exists() {
    [[ -e "$1" || -L "$1" ]]
}

is_managed_file() {
    local path="$1"
    local marker="$2"
    [[ -f "$path" ]] && grep -Fqx "$marker" "$path"
}

load_install_state() {
    local key=""
    local value=""
    local found_state=0
    while IFS='=' read -r key value; do
        case "$key" in
            ELPM_INSTALL_STATE)
                [[ "$value" == "1" ]] || return 1
                found_state=1
                ;;
            BIN_DIR) OLD_BIN_DIR="$value" ;;
            DATA_HOME) OLD_DATA_HOME="$value" ;;
            LOG_FILE) OLD_LOG_FILE="$value" ;;
            LOG_CREATED_BY_INSTALL) OLD_LOG_CREATED="$value" ;;
            DESKTOP_CACHE_PREEXISTED) OLD_DESKTOP_CACHE="$value" ;;
            ICON_CACHE_PREEXISTED) OLD_ICON_CACHE="$value" ;;
            PREFIX_PREEXISTED) PREFIX_PREEXISTED="$value" ;;
            PREFIX_BIN_PREEXISTED) PREFIX_BIN_PREEXISTED="$value" ;;
            BIN_DIR_PREEXISTED) BIN_DIR_PREEXISTED="$value" ;;
            DATA_HOME_PREEXISTED) DATA_HOME_PREEXISTED="$value" ;;
            APPLICATIONS_DIR_PREEXISTED) APPLICATIONS_DIR_PREEXISTED="$value" ;;
            ICONS_DIR_PREEXISTED) ICONS_DIR_PREEXISTED="$value" ;;
            HICOLOR_DIR_PREEXISTED) HICOLOR_DIR_PREEXISTED="$value" ;;
            ICON_SIZE_DIR_PREEXISTED) ICON_SIZE_DIR_PREEXISTED="$value" ;;
            ICON_APPS_DIR_PREEXISTED) ICON_APPS_DIR_PREEXISTED="$value" ;;
            LOCAL_DIR_PREEXISTED) LOCAL_DIR_PREEXISTED="$value" ;;
            CACHE_DIR_PREEXISTED) CACHE_DIR_PREEXISTED="$value" ;;
            ELPM_CACHE_DIR_PREEXISTED) ELPM_CACHE_DIR_PREEXISTED="$value" ;;
        esac
    done < "$STATE_FILE"
    (( found_state ))
}

rollback() {
    local index
    local target
    local backup
    for ((index=${#TARGETS[@]} - 1; index >= 0; index--)); do
        target="${TARGETS[$index]}"
        backup="${BACKUPS[$index]:-}"
        if target_exists "$target"; then
            rm -rf -- "$target"
        fi
        if [[ -n "$backup" ]] && target_exists "$backup"; then
            mkdir -p -- "$(dirname -- "$target")"
            mv -- "$backup" "$target"
        fi
    done
}

finish() {
    local status=$?
    trap - EXIT
    if (( status != 0 && TRANSACTION_ACTIVE )); then
        warn "Installation failed; restoring the previous ELPM files."
        rollback
    fi
    if [[ -n "$STAGE_DIR" ]] && target_exists "$STAGE_DIR"; then
        rm -rf -- "$STAGE_DIR"
    fi
    if (( PREFIX_CREATED )); then
        rmdir -- "$PREFIX" 2>/dev/null || true
    fi
    exit "$status"
}

prepare_target() {
    local target="$1"
    local backup=""
    TARGETS+=("$target")
    if target_exists "$target"; then
        backup="$STAGE_DIR/backup/${#TARGETS[@]}"
        mkdir -p -- "$backup"
        mv -- "$target" "$backup/item"
        backup="$backup/item"
    fi
    BACKUPS+=("$backup")
}

write_launcher() {
    local target="$1"
    {
        printf '%s\n' '#!/usr/bin/env bash' '# ELPM managed launcher'
        printf '%s\n' 'set -euo pipefail'
        printf 'cd %q\n' "$APP_DIR/src"
        printf 'exec %q %q "$@"\n' "$VENV_DIR/bin/python" "$APP_DIR/src/elpm_main.py"
    } > "$target"
    chmod 755 "$target"
}

write_terminal_wrapper() {
    local target="$1"
    {
        printf '%s\n' '#!/usr/bin/env bash' '# ELPM managed terminal wrapper'
        printf '%s\n' 'set -u'
        printf '%q "$@"\n' "$LAUNCHER"
        cat <<'EOF'
status=$?
if (( status != 0 )); then
    printf 'ELPM exited with status %d. Press Enter to close this window: ' "$status"
    read -r _
fi
exit "$status"
EOF
    } > "$target"
    chmod 755 "$target"
}

desktop_quote() {
    local value="$1"
    value="${value//\\/\\\\}"
    value="${value//\"/\\\"}"
    printf '"%s"' "$value"
}

write_desktop_file() {
    local target="$1"
    local name="$2"
    local comment="$3"
    local executable="$4"
    local terminal="$5"
    local mode="${6:-}"
    {
        printf '%s\n' '[Desktop Entry]'
        printf 'Name=%s\n' "$name"
        printf 'Comment=%s\n' "$comment"
        printf '%s\n' 'X-ELPM-Version=2.0.0' 'X-ELPM-Managed=true'
        printf 'Exec=%s' "$(desktop_quote "$executable")"
        [[ -n "$mode" ]] && printf ' %s' "$mode"
        printf '\n'
        printf '%s\n' 'Icon=com.theoffsecdesk.ELPM'
        printf 'Terminal=%s\n' "$terminal"
        printf '%s\n' 'Type=Application' 'Categories=System;Security;'
    } > "$target"
    chmod 644 "$target"
}

while (($#)); do
    case "$1" in
        --prefix)
            (($# >= 2)) || fail '--prefix requires a directory'
            PREFIX="$(resolve_path "$2")"
            shift 2
            ;;
        --bin-dir)
            (($# >= 2)) || fail '--bin-dir requires a directory'
            BIN_DIR="$(resolve_path "$2")"
            shift 2
            ;;
        --yes) YES=1; shift ;;
        --no-sudo) NO_SUDO=1; shift ;;
        --with-gui) WITH_GUI=1; shift ;;
        --with-ebpf) WITH_EBPF=1; shift ;;
        --no-desktop) NO_DESKTOP=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        --allow-root) ALLOW_ROOT=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
done

if (( EUID == 0 && ! ALLOW_ROOT )); then
    fail 'Refusing to install as root. Run as a normal user or explicitly pass --allow-root.'
fi

detect_package_manager
ok "Detected distro ID=${OS_ID:-unknown}, package manager=${PKG_MANAGER:-unknown}, architecture=$ARCH."

if ! find_python; then
    package_text="$(package_command_text "$(python_system_packages)")"
    fail "Python 3.9+ was not found. Install it with: $package_text"
fi
PYTHON_VERSION="$("$PYTHON_BIN" -c 'import platform; print(platform.python_version())')"
PREFIX="$("$PYTHON_BIN" -c 'import pathlib,sys; print(pathlib.Path(sys.argv[1]).resolve())' "$PREFIX")"
BIN_DIR="$("$PYTHON_BIN" -c 'import pathlib,sys; print(pathlib.Path(sys.argv[1]).resolve())' "$BIN_DIR")"
DATA_HOME="$("$PYTHON_BIN" -c 'import pathlib,sys; print(pathlib.Path(sys.argv[1]).resolve())' "$DATA_HOME")"

ok "Using Python $PYTHON_VERSION at $PYTHON_BIN."

if [[ "$PREFIX" == "$REPO_ROOT" || "$PREFIX" == "$REPO_ROOT/"* ]]; then
    fail 'The install prefix must be outside the source checkout.'
fi

APP_DIR="$PREFIX/app"
VENV_DIR="$PREFIX/venv"
STATE_FILE="$PREFIX/.elpm-install-state"
LAUNCHER="$BIN_DIR/elpm"
TERMINAL_WRAPPER="$PREFIX/bin/elpm-terminal"
APPLICATIONS_DIR="$DATA_HOME/applications"
HICOLOR_DIR="$DATA_HOME/icons/hicolor"
ICON_APPS_DIR="$HICOLOR_DIR/512x512/apps"
DESKTOP_FILE="$APPLICATIONS_DIR/com.theoffsecdesk.ELPM.desktop"
GUI_DESKTOP_FILE="$APPLICATIONS_DIR/com.theoffsecdesk.ELPM-gui.desktop"
ICON_FILE="$ICON_APPS_DIR/com.theoffsecdesk.ELPM.png"
ICON_MARKER="$ICON_FILE.elpm-owned"
PREFIX_BIN_DIR="$PREFIX/bin"
ICONS_DIR="$DATA_HOME/icons"
ICON_SIZE_DIR="$HICOLOR_DIR/512x512"
LOCAL_DIR="$HOME_DIR/.local"
CACHE_DIR="$HOME_DIR/.cache"
ELPM_CACHE_DIR="$CACHE_DIR/elpm"

PREFIX_PREEXISTED="$(dir_preexisted "$PREFIX")"
PREFIX_BIN_PREEXISTED="$(dir_preexisted "$PREFIX_BIN_DIR")"
BIN_DIR_PREEXISTED="$(dir_preexisted "$BIN_DIR")"
DATA_HOME_PREEXISTED="$(dir_preexisted "$DATA_HOME")"
APPLICATIONS_DIR_PREEXISTED="$(dir_preexisted "$APPLICATIONS_DIR")"
ICONS_DIR_PREEXISTED="$(dir_preexisted "$ICONS_DIR")"
HICOLOR_DIR_PREEXISTED="$(dir_preexisted "$HICOLOR_DIR")"
ICON_SIZE_DIR_PREEXISTED="$(dir_preexisted "$ICON_SIZE_DIR")"
ICON_APPS_DIR_PREEXISTED="$(dir_preexisted "$ICON_APPS_DIR")"
LOCAL_DIR_PREEXISTED="$(dir_preexisted "$LOCAL_DIR")"
CACHE_DIR_PREEXISTED="$(dir_preexisted "$CACHE_DIR")"
ELPM_CACHE_DIR_PREEXISTED="$(dir_preexisted "$ELPM_CACHE_DIR")"

if [[ -f "$STATE_FILE" ]]; then
    OLD_BIN_DIR=""
    OLD_DATA_HOME=""
    OLD_LOG_FILE=""
    OLD_LOG_CREATED="0"
    OLD_DESKTOP_CACHE="0"
    OLD_ICON_CACHE="0"
    PREFIX_PREEXISTED=""
    PREFIX_BIN_PREEXISTED=""
    BIN_DIR_PREEXISTED=""
    DATA_HOME_PREEXISTED=""
    APPLICATIONS_DIR_PREEXISTED=""
    ICONS_DIR_PREEXISTED=""
    HICOLOR_DIR_PREEXISTED=""
    ICON_SIZE_DIR_PREEXISTED=""
    ICON_APPS_DIR_PREEXISTED=""
    LOCAL_DIR_PREEXISTED=""
    CACHE_DIR_PREEXISTED=""
    ELPM_CACHE_DIR_PREEXISTED=""
    load_install_state || fail "Unrecognized install state at $STATE_FILE; refusing to overwrite it."
    [[ "$OLD_BIN_DIR" == "$BIN_DIR" ]] || fail "This install uses $OLD_BIN_DIR; uninstall it before changing --bin-dir."
    [[ "$OLD_DATA_HOME" == "$DATA_HOME" ]] || fail 'This install uses a different XDG_DATA_HOME; uninstall it before changing it.'
    [[ -n "$OLD_LOG_FILE" ]] || fail 'The install manifest is missing its log path.'
    LOG_FILE="$OLD_LOG_FILE"
    LOG_CREATED_BY_INSTALL="$OLD_LOG_CREATED"
    DESKTOP_CACHE_PREEXISTED="$OLD_DESKTOP_CACHE"
    ICON_CACHE_PREEXISTED="$OLD_ICON_CACHE"
    if target_exists "$LAUNCHER" && ! is_managed_file "$LAUNCHER" '# ELPM managed launcher'; then
        fail "Refusing to overwrite unmanaged launcher: $LAUNCHER"
    fi
    if target_exists "$TERMINAL_WRAPPER" && ! is_managed_file "$TERMINAL_WRAPPER" '# ELPM managed terminal wrapper'; then
        fail "Refusing to overwrite unmanaged file: $TERMINAL_WRAPPER"
    fi
    for target in "$DESKTOP_FILE" "$GUI_DESKTOP_FILE"; do
        if target_exists "$target" && ! grep -Fqx 'X-ELPM-Managed=true' "$target"; then
            fail "Refusing to overwrite unmanaged desktop entry: $target"
        fi
    done
    if target_exists "$ICON_FILE" && ! target_exists "$ICON_MARKER"; then
        fail "Refusing to overwrite unmanaged icon: $ICON_FILE"
    fi
    for target in "$DESKTOP_FILE" "$GUI_DESKTOP_FILE" "$ICON_MARKER"; do
        if target_exists "$target"; then
            REMOVE_DESKTOP=1
        fi
    done
else
    LOG_CREATED_BY_INSTALL=0
    [[ -e "$LOG_FILE" ]] || LOG_CREATED_BY_INSTALL=1
    [[ -f "$APPLICATIONS_DIR/mimeinfo.cache" ]] && DESKTOP_CACHE_PREEXISTED=1
    [[ -f "$HICOLOR_DIR/icon-theme.cache" ]] && ICON_CACHE_PREEXISTED=1
    for target in "$APP_DIR" "$VENV_DIR" "$TERMINAL_WRAPPER" "$LAUNCHER" "$STATE_FILE"; do
        target_exists "$target" && fail "Refusing to overwrite unmanaged path: $target"
    done
    if (( ! NO_DESKTOP )); then
        for target in "$DESKTOP_FILE" "$GUI_DESKTOP_FILE" "$ICON_FILE" "$ICON_MARKER"; do
            target_exists "$target" && fail "Refusing to overwrite unmanaged path: $target"
        done
    fi
fi

if (( DRY_RUN )); then
    ok "Dry run: no files, directories, or logs will be created."
    if "$PYTHON_BIN" -m venv --help >/dev/null 2>&1 &&
        "$PYTHON_BIN" -m ensurepip --version >/dev/null 2>&1; then
        ok 'Python venv and ensurepip are available.'
    else
        warn "If venv support is missing, the installer would request: $(package_command_text "$(venv_system_packages)")"
    fi
    printf 'Plan: copy the checkout to %s/app, create %s/venv, install %s dependencies from the hash lock, verify imports/diagnose/ELPM version, and install %s.\n' \
        "$PREFIX" "$PREFIX" "$([[ "$WITH_GUI" == 1 ]] && printf GUI || printf TUI)" "$LAUNCHER"
    if (( WITH_EBPF )); then
        if command -v bpftrace >/dev/null 2>&1; then
            ok 'bpftrace is already available.'
        else
            warn "Would request: $(package_command_text bpftrace)"
        fi
    else
        printf 'Sensor: report bpftrace availability without installing it; ELPM remains usable in limited mode.\n'
    fi
    if (( NO_DESKTOP )); then
        printf 'Desktop integration: skipped (--no-desktop).\n'
    else
        printf 'Desktop plan: %s and %s; icon name com.theoffsecdesk.ELPM.\n' "$DESKTOP_FILE" "$ICON_FILE"
    fi
    exit 0
fi

mkdir -p -- "$(dirname -- "$LOG_FILE")"
exec > >(tee -a "$LOG_FILE") 2>&1
ok "Logging to $LOG_FILE."

if venv_support_works; then
    ok 'Python venv and ensurepip work.'
else
    warn 'Python venv or ensurepip support is unavailable.'
    read -r -a VENV_PACKAGES <<<"$(venv_system_packages)"
    if ! install_system_packages "${VENV_PACKAGES[@]}"; then
        fail "Install Python venv support and retry: $(package_command_text "$(venv_system_packages)")"
    fi
    venv_support_works || fail 'Python venv support is still unavailable after package installation.'
    ok 'Python venv and ensurepip work after installing the distro package.'
fi

if [[ ! -e "$PREFIX" ]]; then
    PREFIX_CREATED=1
fi
mkdir -p -- "$PREFIX"
STAGE_DIR="$(mktemp -d "$PREFIX/.elpm-transaction.XXXXXX")"
trap finish EXIT
mkdir -p -- "$STAGE_DIR/app" "$STAGE_DIR/output" "$STAGE_DIR/backup"

tar -C "$REPO_ROOT" \
    --exclude='./.git' \
    --exclude='./.venv' \
    --exclude='./venv' \
    --exclude='./build' \
    --exclude='./dist' \
    --exclude='./build-dir' \
    --exclude='./docs' \
    --exclude='./tests' \
    --exclude='./tools' \
    --exclude='./src/build' \
    --exclude='./src/dist' \
    --exclude='./src/build-dir' \
    --exclude='./src/wheels' \
    --exclude='./wheels' \
    --exclude='./RELEASE_NOTES_PREP.md' \
    --exclude='*/__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.whl' \
    --exclude='*/.flatpak-builder' \
    --exclude='./.flatpak-builder' \
    -cf - . | tar -C "$STAGE_DIR/app" -xf -
ok "Copied application files into the install transaction."

if (( WITH_GUI )); then
    LOCK_NAME="requirements-gui.lock"
    REQUIREMENTS_NAME="requirements-gui.txt"
else
    LOCK_NAME="requirements.lock"
    REQUIREMENTS_NAME="requirements.txt"
fi

TARGET_LIST=("$APP_DIR" "$VENV_DIR" "$TERMINAL_WRAPPER" "$LAUNCHER" "$STATE_FILE")
if (( ! NO_DESKTOP )) || [[ -f "$STATE_FILE" ]]; then
    TARGET_LIST+=("$DESKTOP_FILE" "$GUI_DESKTOP_FILE" "$ICON_FILE" "$ICON_MARKER")
fi

TRANSACTION_ACTIVE=1
for target in "${TARGET_LIST[@]}"; do
    prepare_target "$target"
done

mv -- "$STAGE_DIR/app" "$APP_DIR"
mkdir -p -- "$STAGE_DIR/home"
if ! HOME="$STAGE_DIR/home" "$PYTHON_BIN" -m venv "$VENV_DIR"; then
    fail "Could not create $VENV_DIR."
fi
ok "Created isolated virtual environment at $VENV_DIR."

if [[ -f "$APP_DIR/$LOCK_NAME" ]]; then
    HOME="$STAGE_DIR/home" "$VENV_DIR/bin/python" -m pip install --no-cache-dir --upgrade --require-hashes -r "$APP_DIR/$LOCK_NAME"
else
    warn "$LOCK_NAME is missing; falling back to unhashed $REQUIREMENTS_NAME."
    HOME="$STAGE_DIR/home" "$VENV_DIR/bin/python" -m pip install --no-cache-dir --upgrade -r "$APP_DIR/$REQUIREMENTS_NAME"
fi
ok "Installed Python dependencies inside the virtual environment."

write_launcher "$STAGE_DIR/output/elpm"
write_terminal_wrapper "$STAGE_DIR/output/elpm-terminal"

if (( WITH_GUI )); then
    IMPORT_CODE='import psutil, rich, textual, PyQt6; from elpm.tui.app import ELPMApp'
else
    IMPORT_CODE='import psutil, rich, textual; from elpm.tui.app import ELPMApp'
fi
if ! (cd "$APP_DIR/src" && "$VENV_DIR/bin/python" -c "$IMPORT_CODE"); then
    fail 'A required application module could not be imported from the virtual environment.'
fi
ok 'Required Python modules import in the isolated environment.'

if ! (cd "$APP_DIR/src" && "$VENV_DIR/bin/python" diagnose.py); then
    fail 'diagnose.py reported a failure in the copied application.'
fi
ok 'diagnose.py passed in the copied application.'

if ! "$STAGE_DIR/output/elpm" --version; then
    fail 'The isolated elpm launcher failed its version check.'
fi
ok 'elpm --version passed.'

if command -v bpftrace >/dev/null 2>&1; then
    ok "bpftrace is available at $(command -v bpftrace). ELPM still invokes its existing sudo bpftrace sensor; the installer does not run ELPM as root."
elif (( WITH_EBPF )); then
    if install_system_packages bpftrace; then
        command -v bpftrace >/dev/null 2>&1 || warn 'bpftrace is still unavailable; ELPM will run without live eBPF sensor data.'
    else
        warn "bpftrace was not installed. Run: $(package_command_text bpftrace)"
    fi
else
    warn 'bpftrace is not installed; ELPM will run without live eBPF sensor data. Use --with-ebpf to request it.'
fi
printf 'Sensor privilege model is unchanged: the sensor invokes sudo bpftrace; ELPM itself is never automatically run as root.\n'

mkdir -p -- "$BIN_DIR" "$PREFIX/bin"
mv -- "$STAGE_DIR/output/elpm" "$LAUNCHER"
mv -- "$STAGE_DIR/output/elpm-terminal" "$TERMINAL_WRAPPER"
ok "Installed launcher at $LAUNCHER using $VENV_DIR/bin/python."

if (( NO_DESKTOP )); then
    ok 'Desktop integration skipped by --no-desktop.'
    if (( REMOVE_DESKTOP )); then
        if command -v update-desktop-database >/dev/null 2>&1; then
            update-desktop-database "$APPLICATIONS_DIR" || warn 'Could not refresh the desktop database after removing entries.'
        fi
        if command -v gtk-update-icon-cache >/dev/null 2>&1; then
            gtk-update-icon-cache -f -t "$HICOLOR_DIR" || warn 'Could not refresh the icon cache after removing the ELPM icon.'
        fi
    fi
else
    mkdir -p -- "$APPLICATIONS_DIR" "$ICON_APPS_DIR"
    write_desktop_file \
        "$STAGE_DIR/output/com.theoffsecdesk.ELPM.desktop" \
        'ELPM - Enhanced Linux Process Monitor' \
        'Monitor processes and system performance in the terminal' \
        "$TERMINAL_WRAPPER" \
        true
    cp -- "$APP_DIR/src/assets/icons/ELPM.png" "$STAGE_DIR/output/com.theoffsecdesk.ELPM.png"
    printf '%s\n' 'ELPM managed icon' > "$STAGE_DIR/output/com.theoffsecdesk.ELPM.png.elpm-owned"
    mv -- "$STAGE_DIR/output/com.theoffsecdesk.ELPM.desktop" "$DESKTOP_FILE"
    mv -- "$STAGE_DIR/output/com.theoffsecdesk.ELPM.png" "$ICON_FILE"
    mv -- "$STAGE_DIR/output/com.theoffsecdesk.ELPM.png.elpm-owned" "$ICON_MARKER"

    if (( WITH_GUI )); then
        write_desktop_file \
            "$STAGE_DIR/output/com.theoffsecdesk.ELPM-gui.desktop" \
            'ELPM - Enhanced Linux Process Monitor (GUI)' \
            'Monitor processes and system performance in the desktop interface' \
            "$LAUNCHER" \
            false \
            '--gui'
        mv -- "$STAGE_DIR/output/com.theoffsecdesk.ELPM-gui.desktop" "$GUI_DESKTOP_FILE"
    fi

    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$APPLICATIONS_DIR" || warn 'update-desktop-database failed; desktop entry was installed.'
    else
        warn 'update-desktop-database is unavailable; desktop entry was installed without refreshing its database.'
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -f -t "$HICOLOR_DIR" || warn 'gtk-update-icon-cache failed; the icon was installed.'
    else
        warn 'gtk-update-icon-cache is unavailable; the icon was installed without refreshing its cache.'
    fi
    ok "Installed terminal desktop entry and icon; GUI entry: $([[ "$WITH_GUI" == 1 ]] && printf installed || printf not-requested)."
fi

{
    printf '%s\n' 'ELPM_INSTALL_STATE=1'
    printf 'BIN_DIR=%s\n' "$BIN_DIR"
    printf 'DATA_HOME=%s\n' "$DATA_HOME"
    printf 'LOG_FILE=%s\n' "$LOG_FILE"
    printf 'LOG_CREATED_BY_INSTALL=%s\n' "$LOG_CREATED_BY_INSTALL"
    printf 'DESKTOP_CACHE_PREEXISTED=%s\n' "$DESKTOP_CACHE_PREEXISTED"
    printf 'ICON_CACHE_PREEXISTED=%s\n' "$ICON_CACHE_PREEXISTED"
    printf 'PREFIX_PREEXISTED=%s\n' "$PREFIX_PREEXISTED"
    printf 'PREFIX_BIN_PREEXISTED=%s\n' "$PREFIX_BIN_PREEXISTED"
    printf 'BIN_DIR_PREEXISTED=%s\n' "$BIN_DIR_PREEXISTED"
    printf 'DATA_HOME_PREEXISTED=%s\n' "$DATA_HOME_PREEXISTED"
    printf 'APPLICATIONS_DIR_PREEXISTED=%s\n' "$APPLICATIONS_DIR_PREEXISTED"
    printf 'ICONS_DIR_PREEXISTED=%s\n' "$ICONS_DIR_PREEXISTED"
    printf 'HICOLOR_DIR_PREEXISTED=%s\n' "$HICOLOR_DIR_PREEXISTED"
    printf 'ICON_SIZE_DIR_PREEXISTED=%s\n' "$ICON_SIZE_DIR_PREEXISTED"
    printf 'ICON_APPS_DIR_PREEXISTED=%s\n' "$ICON_APPS_DIR_PREEXISTED"
    printf 'LOCAL_DIR_PREEXISTED=%s\n' "$LOCAL_DIR_PREEXISTED"
    printf 'CACHE_DIR_PREEXISTED=%s\n' "$CACHE_DIR_PREEXISTED"
    printf 'ELPM_CACHE_DIR_PREEXISTED=%s\n' "$ELPM_CACHE_DIR_PREEXISTED"
} > "$STATE_FILE"
TRANSACTION_ACTIVE=0

if [[ ":$PATH:" == *":$BIN_DIR:"* ]]; then
    ok "$BIN_DIR is already on PATH."
else
    warn "$BIN_DIR is not on PATH. Add this line to your shell profile:"
    printf 'export PATH="%s:%s"\n' "$BIN_DIR" "\$PATH"
fi

printf '\nInstallation summary\n'
printf '  Application: %s\n  Virtual environment: %s\n  Launcher: %s\n' "$APP_DIR" "$VENV_DIR" "$LAUNCHER"
printf '  Start: %s\n' "$LAUNCHER"
printf '  Update: git pull && ./install.sh\n'
printf '  Uninstall: %s\n' "$REPO_ROOT/uninstall.sh"
ok 'Installation completed. The app runs as the invoking user; eBPF authorization remains the existing sensor behavior.'
