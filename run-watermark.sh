#!/bin/bash
set -euo pipefail

PROJECT_DIR="$HOME/projects/watermark"
PYTHON="$PROJECT_DIR/.venv/bin/python"
SCRIPT="$PROJECT_DIR/watermark.py"
CONFIG="$PROJECT_DIR/watermark.toml"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python virtual environment not found." >&2
    exit 1
fi

if [[ ! -f "$SCRIPT" || ! -f "$CONFIG" ]]; then
    echo "ERROR: Script or configuration file not found." >&2
    exit 1
fi

if [[ "$#" -eq 0 ]]; then
    echo "ERROR: No input files supplied." >&2
    exit 1
fi

exec "$PYTHON" "$SCRIPT" --config "$CONFIG" "$@"
