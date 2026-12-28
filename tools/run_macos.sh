#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON=${PYTHON:-python3.13}

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "Python 3.13 was not found. Install Python 3.13 and retry." >&2
    exit 1
fi

if ! "$PYTHON" -c 'import sys; assert sys.version_info[:2] == (3, 13)' 2>/dev/null; then
    echo "iPhoneDesk requires Python 3.13 for this source preview." >&2
    exit 1
fi

if ! "$PYTHON" -c 'import av, cryptography, pymobiledevice3, PySide6' 2>/dev/null; then
    echo "Missing runtime dependencies. Install compatible macOS wheels in this Python 3.13 environment." >&2
    echo "The current requirements lock is Windows-oriented; do not bypass hash verification." >&2
    exit 1
fi

cd "$ROOT"
export PYTHONPATH="$ROOT/app${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" "$ROOT/app/desk.py" "$@"
