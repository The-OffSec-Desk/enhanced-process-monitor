#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

VENV_PYTHON="$SCRIPT_DIR/../venv/bin/python"
if [ ! -x "$VENV_PYTHON" ]; then
    echo "ELPM virtual-environment interpreter not found: $VENV_PYTHON" >&2
    echo "Create the project venv and install the required dependencies first." >&2
    exit 1
fi

exec "$VENV_PYTHON" -m elpm.tui "$@"
