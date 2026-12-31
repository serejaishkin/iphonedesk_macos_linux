"""Private JSON lines over stdio to an installed local CLI."""

import json
import os
import platform
import queue
import signal
import subprocess
import sys
import threading
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory

import psutil

if os.name == "nt":
    import pywintypes
    import win32api
    import win32con
    import win32job
else:
    pywintypes = win32api = win32con = win32job = None

WIN32_ERRORS = (pywintypes.error,) if pywintypes is not None else ()
PROCESS_ERRORS = (OSError, ValueError, RuntimeError, psutil.Error) + WIN32_ERRORS
from PySide6.QtCore import QObject, Qt, Signal, Slot

from iphonedesk.chat_options import PROVIDERS

MAX_LINE = 8 * 1024 * 1024  # Includes a base64 phone screenshot in a tool response.


def _npm_binaries(folder):
    """Locate the platform-native Codex payload behind its npm launcher."""
    machine = platform.machine().lower()
    if os.name == "nt":
        arches = ("arm64", "x64") if machine in ("arm64", "aarch64") else ("x64", "arm64")
        suffix = ".exe"
    elif sys.platform == "darwin":
        arches = ("arm64", "x64") if machine in ("arm64", "aarch64") else ("x64", "arm64")
        suffix = ""
    else:
        return
    scope = folder / "node_modules" / "@openai"
    package = scope / "codex"
    for arch in arches:
        if os.name == "nt":
            package_name = f"codex-win32-{arch}"
            target = "aarch64-pc-windows-msvc" if arch == "arm64" else "x86_64-pc-windows-msvc"
        else:
            package_name = f"codex-darwin-{arch}"
            target = "aarch64-apple-darwin" if arch == "arm64" else "x86_64-apple-darwin"
        roots = [
            package / "node_modules" / "@openai" / package_name,
            scope / package_name,
            package,
        ]
        with suppress(OSError, RuntimeError):
            resolved = (folder / "codex").resolve()
            resolved_package = resolved.parent.parent
            roots.extend((
                resolved_package / "node_modules" / "@openai" / package_name,
                resolved_package.parent / package_name,
            ))
        for root in roots:
            vendor = root / "vendor" / target
            yield vendor / "bin" / ("codex" + suffix)
            yield vendor / ("codex" + suffix)


def executable(name):
    """Find an executable on PATH without invoking a shell or the current directory."""
    folders = [Path(item.strip('"')) for item in os.get_exec_path() if item]
    home = Path.home()
    folders.append(home / ".local" / "bin")
    if sys.platform == "darwin":
        folders.extend((
            Path("/opt/homebrew/bin"),
            Path("/usr/local/bin"),
            home / ".npm-global" / "bin",
            home / ".volta" / "bin",
        ))
        for version in (home / ".nvm" / "versions" / "node").glob("*/bin"):
            folders.append(version)
    if os.name == "nt" and (npm := os.environ.get("APPDATA")):
        folders.append(Path(npm) / "npm")
    cwd = Path.cwd().resolve()
    for folder in folders:
        try:
            if not folder.is_absolute() or (os.name == "nt" and folder.drive.startswith("\\\\")) or folder.resolve() == cwd:
                continue
        except (OSError, RuntimeError):
            continue
        candidates = [folder / (name + ".exe")] if os.name == "nt" else [folder / name]
        if name == "codex":
            for binary in _npm_binaries(folder):
                if binary.is_file() and (os.name == "nt" or os.access(binary, os.X_OK)):
                    return binary
        for binary in candidates:
            if not binary.is_file() or (os.name != "nt" and not os.access(binary, os.X_OK)):
                continue
            # The npm Codex shim is JavaScript; use its native payload instead.
            if name == "codex" and os.name != "nt" and binary.resolve().suffix == ".js":
                continue
            return binary
    return None


def installed_providers():
    """Inspect local launchers only. Authentication and model checks are separate."""
    found = []
    for name in PROVIDERS:
        with suppress(OSError, RuntimeError):
            if executable(name):
                found.append(name)
    return tuple(found)


def _command():
    if not (exe := executable("codex")):
        return None
    # Per-process overrides only. Thread isolation additionally excludes configured MCP servers.
    command = [str(exe), "app-server", "--listen", "stdio://"]
    command.extend(["-c", "notify=[]", "-c", 'web_search="disabled"'])
    for feature in ("plugins", "apps", "hooks", "shell_tool"):
        command.extend(["--disable", feature])
    return command


def _own_process(pid):
    """Assign the suspended process before it can spawn children outside the job."""
    job = win32job.CreateJobObject(None, "")
    level = win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job, level)
    limits["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, level, limits)
    handle = win32api.OpenProcess(win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, pid)
    try:
        win32job.AssignProcessToJobObject(job, handle)
    finally:
        handle.Close()
    return job


class _Server:
    """Keep both blocking pipes off Qt. Closing the job also releases a blocked write."""

    def __init__(self):
        self.outbox = queue.Queue(maxsize=16)
        self.lock = threading.Lock()
        self.job = None
        self.process_pid = None
        self.closed = False

    def stop(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            job, self.job = self.job, None
            pid, self.process_pid = self.process_pid, None
        if job is not None:
            job.Close()
        elif os.name != "nt" and pid is not None:
            with suppress(ProcessLookupError, PermissionError):
                os.killpg(pid, signal.SIGKILL)
        with suppress(queue.Full):
            self.outbox.put_nowait(None)

    def _write(self, pipe):
        try:
            while not self.closed and (line := self.outbox.get()) is not None:
                pipe.write(line)
                pipe.flush()
        except (OSError, ValueError):
            self.stop()

    def _exchange(self, process, deliver):
        if os.name == "nt":
            job = _own_process(process.pid)
            with self.lock:
                if self.closed:
                    job.Close()
                    return
                self.job = job
            psutil.Process(process.pid).resume()
        else:
            with self.lock:
                if self.closed:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    return
                self.process_pid = process.pid
        threading.Thread(target=self._write, args=(process.stdin,), name="Chat input", daemon=True).start()
        deliver(None)
        while not self.closed and (line := process.stdout.readline(MAX_LINE + 1)):
            if len(line) > MAX_LINE or not line.endswith(b"\n"):
                break
            value = json.loads(line.decode("utf-8"))
            if not isinstance(value, dict):
                break
            deliver(value)

    def run(self, deliver, command_factory):
        reason = "failed"
        try:
            # Windows uses a suspended-process Job Object; POSIX uses a
            # dedicated process group so stop() can terminate all descendants.
            command = command_factory()
            if command is None:
                reason = "missing"
                return
            if self.closed:
                return
            launch = {
                "stdin": subprocess.PIPE,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.DEVNULL,
            }
            if os.name == "nt":
                launch["creationflags"] = subprocess.CREATE_NO_WINDOW | win32con.CREATE_SUSPENDED
            else:
                launch["start_new_session"] = True
            with TemporaryDirectory(prefix="iphonedesk-chat-", ignore_cleanup_errors=True) as cwd:
                launch["cwd"] = cwd
                with subprocess.Popen(command, executable=command[0], **launch) as process:
                    try:
                        self._exchange(process, deliver)
                    finally:
                        self.stop()
                        if os.name == "nt":
                            process.kill()  # Also covers failure to assign the suspended process.
                        else:
                            with suppress(ProcessLookupError):
                                os.killpg(process.pid, signal.SIGKILL)
        except PROCESS_ERRORS:
            pass  # Never forward local paths, command output or diagnostics into a chat.
        finally:
            with suppress(RuntimeError):  # The window may have already been destroyed.
                deliver(reason)


class ChatProcess(QObject):
    """Single-use transport. Only the owner thread emits public signals."""

    started = Signal()
    message = Signal(dict)
    stopped = Signal(str)
    _incoming = Signal(object)

    def __init__(self, parent=None, *, command_factory=None):
        super().__init__(parent)
        self._command_factory = command_factory
        self._server = _Server()
        self._used = self._ready = self._closed = False
        self._incoming.connect(self._deliver, Qt.ConnectionType.QueuedConnection)
        self.destroyed.connect(self._server.stop)

    def start(self):
        if self._used or self._closed:
            return
        self._used = True
        threading.Thread(
            target=self._server.run,
            args=(self._incoming.emit, self._command_factory or _command),
            name="Chat CLI",
            daemon=True,
        ).start()

    @Slot(object)
    def _deliver(self, value):
        if isinstance(value, str):
            self._ready = False
            self.stopped.emit("closed" if self._closed else value)
        elif not self._closed:
            if value is None:
                self._ready = True
                self.started.emit()
            else:
                self.message.emit(value)

    def send(self, message):
        if not self._ready or self._server.closed or not isinstance(message, dict):
            return False
        try:
            line = json.dumps(message, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            data = (line + "\n").encode("utf-8")
            if len(data) > MAX_LINE:
                return False
            self._server.outbox.put_nowait(data)
        except (TypeError, ValueError, RecursionError, queue.Full):
            return False
        return True

    def close(self):
        if not self._closed:
            self._closed = True
            self._server.stop()
