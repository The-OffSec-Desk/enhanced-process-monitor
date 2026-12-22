#!/usr/bin/env bash
set -euo pipefail

HOME_DIR="${HOME:?HOME must be set}"
PREFIX="$HOME_DIR/.local/share/elpm"
BIN_DIR=""
DATA_HOME=""
BIN_DIR_SET=0
DATA_HOME_SET=0
PURGE=0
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

usage() {
    cat <<'EOF'
Usage: ./uninstall.sh [options]

Options:
  --prefix DIR      ELPM install prefix (default: ~/.local/share/elpm)
  --bin-dir DIR     Launcher directory (defaults to the saved install path)
  --data-home DIR   Desktop/icon data directory (defaults to saved install path)
  --purge           Remove ELPM configuration/history if this version has any
  --help            Show this help
EOF
}

say() {
    printf '%s\n' "$*"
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
        "~") printf '%s\n' "$HOME_DIR" ;;
        \~/*) printf '%s/%s\n' "$HOME_DIR" "${path#~/}" ;;
        /*) printf '%s\n' "$path" ;;
        *) printf '%s/%s\n' "$PWD" "$path" ;;
    esac
}

target_exists() {
    [[ -e "$1" || -L "$1" ]]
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
            BIN_DIR_SET=1
            shift 2
            ;;
        --data-home)
            (($# >= 2)) || fail '--data-home requires a directory'
            DATA_HOME="$(resolve_path "$2")"
            DATA_HOME_SET=1
            shift 2
            ;;
        --purge) PURGE=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
done

command -v realpath >/dev/null 2>&1 || fail 'realpath is required to resolve the install prefix safely.'
PREFIX="$(realpath -m -- "$(resolve_path "$PREFIX")")"
STATE_FILE="$PREFIX/.elpm-install-state"
[[ -f "$STATE_FILE" ]] || fail "No ELPM install manifest found at $STATE_FILE; nothing was removed."

ELPM_INSTALL_STATE=""
SAVED_BIN_DIR=""
SAVED_DATA_HOME=""
LOG_FILE=""
LOG_CREATED_BY_INSTALL="0"
DESKTOP_CACHE_PREEXISTED="1"
ICON_CACHE_PREEXISTED="1"
DESKTOP_CACHE_PREEXISTED="1"
ICON_CACHE_PREEXISTED="1"
key=""
value=""
while IFS='=' read -r key value; do
    case "$key" in
        ELPM_INSTALL_STATE) ELPM_INSTALL_STATE="$value" ;;
        BIN_DIR) SAVED_BIN_DIR="$value" ;;
        DATA_HOME) SAVED_DATA_HOME="$value" ;;
        LOG_FILE) LOG_FILE="$value" ;;
        LOG_CREATED_BY_INSTALL) LOG_CREATED_BY_INSTALL="$value" ;;
        DESKTOP_CACHE_PREEXISTED) DESKTOP_CACHE_PREEXISTED="$value" ;;
        ICON_CACHE_PREEXISTED) ICON_CACHE_PREEXISTED="$value" ;;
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
[[ "$ELPM_INSTALL_STATE" == "1" ]] || fail "Unrecognized install manifest at $STATE_FILE; nothing was removed."

if (( ! BIN_DIR_SET )); then
    BIN_DIR="$SAVED_BIN_DIR"
elif [[ "$(realpath -m -- "$BIN_DIR")" != "$SAVED_BIN_DIR" ]]; then
    fail "This install uses $SAVED_BIN_DIR; use that path or omit --bin-dir."
fi
if (( ! DATA_HOME_SET )); then
    DATA_HOME="$SAVED_DATA_HOME"
elif [[ "$(realpath -m -- "$DATA_HOME")" != "$SAVED_DATA_HOME" ]]; then
    fail "This install uses $SAVED_DATA_HOME; use that path or omit --data-home."
fi
[[ -n "$BIN_DIR" && -n "$DATA_HOME" ]] || fail 'The install manifest is missing its launcher or data directory.'
[[ -n "$PREFIX_PREEXISTED" && -n "$BIN_DIR_PREEXISTED" ]] || fail 'The install manifest is missing directory ownership details.'

APP_DIR="$PREFIX/app"
VENV_DIR="$PREFIX/venv"
PREFIX_BIN_DIR="$PREFIX/bin"
TERMINAL_WRAPPER="$PREFIX/bin/elpm-terminal"
LAUNCHER="$BIN_DIR/elpm"
APPLICATIONS_DIR="$DATA_HOME/applications"
HICOLOR_DIR="$DATA_HOME/icons/hicolor"
ICON_FILE="$HICOLOR_DIR/512x512/apps/com.theoffsecdesk.ELPM.png"
ICON_MARKER="$ICON_FILE.elpm-owned"
ICON_APPS_DIR="$HICOLOR_DIR/512x512/apps"
ICON_SIZE_DIR="$HICOLOR_DIR/512x512"
ICONS_DIR="$DATA_HOME/icons"
LOCAL_DIR="$HOME_DIR/.local"
CACHE_DIR="$HOME_DIR/.cache"
ELPM_CACHE_DIR="$CACHE_DIR/elpm"
DESKTOP_FILE="$APPLICATIONS_DIR/com.theoffsecdesk.ELPM.desktop"
GUI_DESKTOP_FILE="$APPLICATIONS_DIR/com.theoffsecdesk.ELPM-gui.desktop"

if [[ -f "$LAUNCHER" ]] && grep -Fqx '# ELPM managed launcher' "$LAUNCHER"; then
    rm -f -- "$LAUNCHER"
    say "Removed launcher: $LAUNCHER"
else
    warn "Launcher was not an ELPM-managed file and was preserved: $LAUNCHER"
fi

if [[ -f "$TERMINAL_WRAPPER" ]] && grep -Fqx '# ELPM managed terminal wrapper' "$TERMINAL_WRAPPER"; then
    rm -f -- "$TERMINAL_WRAPPER"
    say "Removed terminal wrapper: $TERMINAL_WRAPPER"
else
    warn "Terminal wrapper was not an ELPM-managed file and was preserved: $TERMINAL_WRAPPER"
fi

for desktop_file in "$DESKTOP_FILE" "$GUI_DESKTOP_FILE"; do
    if [[ -f "$desktop_file" ]] && grep -Fqx 'X-ELPM-Managed=true' "$desktop_file"; then
        rm -f -- "$desktop_file"
        say "Removed desktop entry: $desktop_file"
    fi
done

if [[ -f "$ICON_MARKER" ]] && grep -Fqx 'ELPM managed icon' "$ICON_MARKER"; then
    rm -f -- "$ICON_FILE" "$ICON_MARKER"
    say "Removed icon: $ICON_FILE"
fi

for managed_path in "$APP_DIR" "$VENV_DIR"; do
    if target_exists "$managed_path"; then
        rm -rf -- "$managed_path"
        say "Removed: $managed_path"
    fi
done

if target_exists "$STATE_FILE"; then
    rm -f -- "$STATE_FILE"
    say "Removed install manifest: $STATE_FILE"
fi

if command -v update-desktop-database >/dev/null 2>&1 && [[ -d "$APPLICATIONS_DIR" ]]; then
    update-desktop-database "$APPLICATIONS_DIR" || warn 'Could not refresh the desktop database.'
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1 && [[ -d "$HICOLOR_DIR" ]]; then
    gtk-update-icon-cache -f -t "$HICOLOR_DIR" || warn 'Could not refresh the icon cache.'
fi

if [[ "$DESKTOP_CACHE_PREEXISTED" == "0" && -f "$APPLICATIONS_DIR/mimeinfo.cache" ]]; then
    other_desktop_file="$(find "$APPLICATIONS_DIR" -mindepth 1 -maxdepth 1 ! -name mimeinfo.cache -print -quit)"
    if [[ -z "$other_desktop_file" ]]; then
        rm -f -- "$APPLICATIONS_DIR/mimeinfo.cache"
        say "Removed generated desktop database cache: $APPLICATIONS_DIR/mimeinfo.cache"
    fi
fi
for entry in \
    "$ICON_APPS_DIR|$ICON_APPS_DIR_PREEXISTED" \
    "$ICON_SIZE_DIR|$ICON_SIZE_DIR_PREEXISTED"; do
    empty_dir="${entry%%|*}"
    preexisted="${entry#*|}"
    if [[ -d "$empty_dir" ]] && [[ "$preexisted" == "0" ]] && rmdir -- "$empty_dir" 2>/dev/null; then
        say "Removed empty directory: $empty_dir"
    fi
done
if [[ "$ICON_CACHE_PREEXISTED" == "0" && -f "$HICOLOR_DIR/icon-theme.cache" ]]; then
    other_icon_path="$(find "$HICOLOR_DIR" -mindepth 1 -maxdepth 1 ! -name icon-theme.cache -print -quit)"
    if [[ -z "$other_icon_path" ]]; then
        rm -f -- "$HICOLOR_DIR/icon-theme.cache"
        say "Removed generated icon cache: $HICOLOR_DIR/icon-theme.cache"
    fi
fi

for entry in \
    "$PREFIX_BIN_DIR|$PREFIX_BIN_PREEXISTED" \
    "$PREFIX|$PREFIX_PREEXISTED" \
    "$BIN_DIR|$BIN_DIR_PREEXISTED" \
    "$APPLICATIONS_DIR|$APPLICATIONS_DIR_PREEXISTED" \
    "$ICON_APPS_DIR|$ICON_APPS_DIR_PREEXISTED" \
    "$ICON_SIZE_DIR|$ICON_SIZE_DIR_PREEXISTED" \
    "$HICOLOR_DIR|$HICOLOR_DIR_PREEXISTED" \
    "$ICONS_DIR|$ICONS_DIR_PREEXISTED" \
    "$DATA_HOME|$DATA_HOME_PREEXISTED" \
    "$LOCAL_DIR|$LOCAL_DIR_PREEXISTED"; do
    empty_dir="${entry%%|*}"
    preexisted="${entry#*|}"
    if [[ -d "$empty_dir" ]] && [[ "$preexisted" == "0" ]] && rmdir -- "$empty_dir" 2>/dev/null; then
        say "Removed empty directory: $empty_dir"
    fi
done

if [[ "$LOG_CREATED_BY_INSTALL" == "1" && -n "$LOG_FILE" && -f "$LOG_FILE" ]]; then
    rm -f -- "$LOG_FILE"
    say "Removed installer log: $LOG_FILE"
    if [[ "$ELPM_CACHE_DIR_PREEXISTED" == "0" ]]; then
        rmdir -- "$ELPM_CACHE_DIR" 2>/dev/null || true
    fi
    if [[ "$CACHE_DIR_PREEXISTED" == "0" ]]; then
        rmdir -- "$CACHE_DIR" 2>/dev/null || true
    fi
fi

if (( PURGE )); then
    say 'No persistent ELPM configuration or history files exist in this version; nothing to purge.'
fi

say 'Uninstall complete. Directories containing other user files were left untouched.'
