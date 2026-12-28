"""Build a lightweight macOS .app preview from the existing PySide6 sources.

This is a development bundle, not a self-contained release: Python 3.13 and the
locked application dependencies must already be installed on the target Mac.
"""

import argparse
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

if not __package__:
    ROOT = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(ROOT / "app"))
else:
    ROOT = Path(__file__).resolve().parents[1]

from support import APP_NAME, VERSION, app_sources

BUILD_DIR = ROOT / ".build"


def app_bundle(output: Path) -> Path:
    if sys.platform != "darwin":
        raise RuntimeError("Build the macOS app on macOS.")
    if sys.version_info[:2] != (3, 13):
        raise RuntimeError("Use 64-bit Python 3.13 to build the preview.")
    try:
        import av  # noqa: F401
        import cryptography  # noqa: F401
        import pymobiledevice3  # noqa: F401
        import PySide6  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Missing runtime dependencies. Install the macOS-compatible "
            "application dependencies in this Python 3.13 environment first."
        ) from exc

    output = output.expanduser().resolve()
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    bundle = output / f"{APP_NAME}.app"
    macos = bundle / "Contents" / "MacOS"
    resources = bundle / "Contents" / "Resources"
    app_dir = resources / "app"
    macos.mkdir(parents=True)
    app_dir.mkdir(parents=True)

    for relative in sorted(set(app_sources().values())):
        source = ROOT / "app" / relative
        if not source.is_file():
            raise FileNotFoundError(f"Missing application module: {source}")
        target = app_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    plist = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleExecutable": APP_NAME,
        "CFBundleIdentifier": "com.serejaishkin.iPhoneDesk",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION.split("-", 1)[0],
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSAppleEventsUsageDescription": "iPhoneDesk communicates with your connected iPhone.",
        "NSBluetoothAlwaysUsageDescription": "iPhoneDesk may use Bluetooth for device discovery.",
        "NSCameraUsageDescription": "iPhoneDesk does not use the Mac camera.",
        "NSPrincipalClass": "NSApplication",
    }
    with (bundle / "Contents" / "Info.plist").open("wb") as stream:
        plistlib.dump(plist, stream, sort_keys=True)
    (bundle / "Contents" / "PkgInfo").write_bytes(b"APPL????")

    launcher = f"""#!/bin/sh
set -eu
RESOURCES="$(CDPATH= cd -- "$(dirname -- "$0")/../Resources" && pwd)"
APP="$RESOURCES/app"
LOG_DIR="$HOME/Library/Logs/iPhoneDesk"
mkdir -p "$LOG_DIR"
export PYTHONPATH="$APP"
export QT_MAC_WANTS_LAYER=1
PATH="/Library/Frameworks/Python.framework/Versions/3.13/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
export PATH
PYTHON="$(command -v python3.13 || true)"
if [ -z "$PYTHON" ]; then
  osascript -e 'display alert "Python 3.13 is required" message "Install Python 3.13 and the iPhoneDesk dependencies, then reopen the app."'
  exit 1
fi
if ! "$PYTHON" -c 'import av, cryptography, pymobiledevice3, PySide6' >/dev/null 2>&1; then
  osascript -e 'display alert "iPhoneDesk dependencies are missing" message "Install the macOS-compatible dependencies in Python 3.13. See docs/MACOS.md."'
  exit 1
fi
exec "$PYTHON" "$APP/desk.py" >>"$LOG_DIR/launch.log" 2>&1
"""
    executable = macos / APP_NAME
    executable.write_text(launcher, encoding="utf-8")
    executable.chmod(0o755)
    return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=BUILD_DIR / VERSION / "macos")
    parser.add_argument("--dmg", action="store_true", help="Create a DMG containing the app bundle")
    args = parser.parse_args()
    output = args.out.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    bundle = app_bundle(output)
    print(f"Created {bundle}")
    if args.dmg:
        image = output / f"{APP_NAME}-{VERSION}-macOS.dmg"
        subprocess.run(
            ["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", str(bundle),
             "-ov", "-format", "UDZO", str(image)],
            check=True,
            timeout=180,
        )
        print(f"Created {image}")


if __name__ == "__main__":
    main()
