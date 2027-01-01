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

if ! "$PYTHON" -c 'import av, cryptography, pymobiledevice3, PySide6; from PySide6.QtDBus import QDBusConnection' 2>/dev/null; then
    echo "Missing runtime dependencies or QtDBus support. Install the pinned Linux dependencies first:" >&2
    echo "python -m pip install --require-hashes -r requirements.txt" >&2
    exit 1
fi

cd "$ROOT"
export PYTHONPATH="$ROOT/app${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" "$ROOT/app/desk.py" "$@"
