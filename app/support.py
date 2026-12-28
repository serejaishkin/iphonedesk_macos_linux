"""Version, profile paths and platform capabilities. No device I/O."""

import os
import re
import sys
from pathlib import Path

VERSION = "3.0.2"
APP_NAME = "iPhoneDesk"
# Wi-Fi records use DPAPI on Windows and the login Keychain on macOS.
WIFI_ENROLLMENT_SUPPORTED = sys.platform in {"win32", "darwin"}
LAUNCHER = APP_NAME + ".exe"
LEGACY_LAUNCHER = "iPhone Desk.exe"
ROOT = Path(__file__).resolve().parent

# Both Windows builds and the isolated verifier share this explicit allowlist.
APP_MODULES = (
    "desk",
    "deskctl",
    "probe",
    "selfcheck",
    "support",
    "iphonedesk.chat",
    "iphonedesk.chat_history",
    "iphonedesk.chat_options",
    "iphonedesk.chat_process",
    "iphonedesk.claude",
    "iphonedesk.commands.chat",
    "iphonedesk.commands.cli",
    "iphonedesk.commands.control",
    "iphonedesk.commands.local_pipe",
    "iphonedesk.commands.schema",
    "iphonedesk.connection",
    "iphonedesk.device.clipboard",
    "iphonedesk.device.link",
    "iphonedesk.device.pairing",
    "iphonedesk.device.picture",
    "iphonedesk.device.probe",
    "iphonedesk.device.profile",
    "iphonedesk.device.wifi_address",
    "iphonedesk.device.wifi_trust",
    "iphonedesk.device.wireless",
    "iphonedesk.diagnostics",
    "iphonedesk.engine",
    "iphonedesk.inputs",
    "iphonedesk.media.audio",
    "iphonedesk.media.capture",
    "iphonedesk.media.diagnostics",
    "iphonedesk.media.movie",
    "iphonedesk.media.session",
    "iphonedesk.memory",
    "iphonedesk.memory_text",
    "iphonedesk.platform",
    "iphonedesk.platform.windows",
    "iphonedesk.platform.windows.dpapi",
    "iphonedesk.platform.macos",
    "iphonedesk.platform.macos.keychain",
    "iphonedesk.metrics",
    "iphonedesk.recovery",
    "iphonedesk.ui.chat",
    "iphonedesk.ui.chat_memory",
    "iphonedesk.ui.chat_review",
    "iphonedesk.ui.chat_settings",
    "iphonedesk.ui.diagnostics",
    "iphonedesk.ui.keyboard",
    "iphonedesk.ui.language",
    "iphonedesk.ui.media",
    "iphonedesk.ui.picker",
    "iphonedesk.ui.preferences",
    "iphonedesk.ui.screen",
    "iphonedesk.ui.startup",
    "iphonedesk.ui.style",
    "iphonedesk.ui.taskbar_windows",
    "iphonedesk.ui.taskbar",
    "iphonedesk.ui.widgets",
    "iphonedesk.ui.window",
    "iphonedesk.update_key",
    "iphonedesk.updates",
    "iphonedesk.video",
)


def app_sources():
    """Map each allowed import, including package initializers, to its path under app/."""
    files = {}
    for name in APP_MODULES:
        parts = name.split(".")
        for depth in range(1, len(parts)):
            package = parts[:depth]
            files[".".join(package)] = "/".join(package) + "/__init__.py"
        files[name] = "/".join(parts) + ".py"
    return files


def portable_layout(root, runtime):
    return (
        root.name == "app" and runtime == root.parent / "runtime" and (runtime / "python313._pth").is_file()
    )


def local_data_dir(platform=None, environ=None, home=None):
    """Return the per-user data directory without assuming a Windows profile."""
    platform = sys.platform if platform is None else platform
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    if platform == "win32":
        base = Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    elif platform == "darwin":
        base = home / "Library" / "Application Support"
    elif platform.startswith("linux"):
        configured = environ.get("XDG_DATA_HOME")
        base = Path(configured) if configured else home / ".local" / "share"
    else:
        raise RuntimeError("Unsupported operating system")
    if not base.is_absolute():
        raise RuntimeError("No absolute per-user data directory")
    return base / APP_NAME


def state_dir(root, portable):
    # Keep existing checkout data in the repository. Packaged installs use OS conventions.
    if not portable and (root.parent / ".git").exists():
        return root.parent
    return local_data_dir()


PORTABLE = portable_layout(ROOT, Path(sys.executable).resolve().parent)
STATE = state_dir(ROOT, PORTABLE)
REQUIREMENTS = ROOT / "requirements.lock" if PORTABLE else ROOT.parent / "requirements.txt"
# The installed launcher is stable across side-by-side application updates.
INSTALL = (
    ROOT.parents[2]
    if PORTABLE and ROOT.parents[1].name == "versions" and (ROOT.parents[2] / LAUNCHER).is_file()
    else None
)
EDITION = "installed" if INSTALL else "portable" if PORTABLE else "source"


def package_name(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def dependencies(path=REQUIREMENTS):
    packages = {}
    from packaging.requirements import Requirement

    for line in path.read_text(encoding="ascii").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        tokens = line.split()
        hashes = [token for token in tokens if token.startswith("--hash=")]
        requirement = " ".join(token for token in tokens if not token.startswith("--hash="))
        parsed = Requirement(requirement)
        if parsed.marker and not parsed.marker.evaluate({"sys_platform": sys.platform}):
            continue
        name = package_name(parsed.name)
        specifiers = list(parsed.specifier)
        if (
            len(specifiers) != 1
            or specifiers[0].operator != "=="
            or specifiers[0].version.endswith(".*")
        ):
            raise ValueError(f"Expected one exact version pin for {name}")
        version = specifiers[0].version
        if not hashes or not all(re.fullmatch(r"--hash=sha256:[a-f0-9]{64}", h) for h in hashes):
            raise ValueError(f"Missing or invalid download hash for {name}")
        if name in packages or not re.fullmatch(r"[a-z0-9-]+", name):
            raise ValueError("Invalid or duplicate package")
        packages[name] = version, {h.split(":")[1] for h in hashes}
    required = {"pymobiledevice3", "av", "pyside6-essentials", "shiboken6"}
    if sys.platform == "win32":
        required.add("pywin32")
    if not required <= packages.keys():
        raise ValueError("Incomplete dependency list")
    return packages
