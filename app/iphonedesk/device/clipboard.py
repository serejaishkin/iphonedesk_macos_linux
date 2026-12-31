"""Explicit paste, screenshots and opt-in copies. No history, content logs or background reads of PC data."""

import asyncio
import contextlib
import time
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass

if sys.platform == "win32":
    import win32clipboard as winclip
else:
    winclip = None
from pymobiledevice3.remote.core_device.pasteboard_service import (
    PASTEBOARD_CHANGED_NOTIFICATION,
    POLICY_ALL_PROMISED,
    POLICY_PROMISE_SECONDARY,
    PasteboardService,
)
from pymobiledevice3.services.notification_proxy import NotificationProxyService
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMimeData
from PySide6.QtGui import QClipboard, QGuiApplication, QImage, QImageReader, QPixmap

from iphonedesk.device.link import MAX_IMAGE, MAX_TEXT, clip_revision, protected_clipboard

TEXT_TYPES = ("public.utf8-plain-text", "public.plain-text", "public.text", "public.url")
IMAGE_TYPES = {"public.png": b"png", "public.jpeg": b"jpeg"}
MAX_PIXELS = 24_000_000
_clipboard_lock = threading.Lock()
_clipboard_revision = 1
_clipboard_watched = False


def _clipboard_changed(mode):
    if mode == QClipboard.Mode.Clipboard:
        global _clipboard_revision
        with _clipboard_lock:
            _clipboard_revision += 1


def watch_clipboard():
    """Track external clipboard changes without reading clipboard contents."""
    global _clipboard_watched
    if sys.platform not in {"darwin", "linux"} or _clipboard_watched:
        return
    QGuiApplication.clipboard().changed.connect(_clipboard_changed)
    _clipboard_watched = True


def clipboard_sequence():
    if winclip is not None:
        return winclip.GetClipboardSequenceNumber()
    if sys.platform in {"darwin", "linux"}:
        with _clipboard_lock:
            return _clipboard_revision
    return 0


def is_busy_error(error):
    return bool(winclip is not None and isinstance(error, winclip.error) and error.funcname == "OpenClipboard")


def pc_content(mime):
    """Return text or PNG bytes only on an explicit paste or copy command."""
    if mime is None:
        return None
    if mime.hasText() and mime.text():
        return mime.text().replace("\r\n", "\n").replace("\r", "\n")
    if mime.hasImage():
        img = mime.imageData()
        if isinstance(img, QPixmap):
            img = img.toImage()
        if not isinstance(img, QImage) or img.isNull():
            raise ValueError("이미지를 읽을 수 없습니다.")
        if img.width() * img.height() > MAX_PIXELS:
            raise ValueError("이미지가 너무 큽니다. 화면 일부를 복사해 주세요.")
        data = QByteArray()
        buf = QBuffer(data)
        if not buf.open(QIODevice.OpenModeFlag.WriteOnly) or not img.save(buf, "PNG"):
            raise ValueError("PNG로 변환할 수 없습니다.")
        buf.close()
        if len(data) > MAX_IMAGE:
            raise ValueError("PNG 이미지가 8 MB를 넘습니다.")
        return bytes(data)
    return None


@dataclass(frozen=True, repr=False)
class Copy:
    scope: tuple
    sequence: int
    started: float
    text: str = ""
    dib: bytes = b""
    png: bytes = b""


def public_item(snapshot):
    """Reject multi-item, explicitly private and unsupported representations before requesting data."""
    if protected_clipboard(snapshot):
        return None
    items = snapshot["pasteboard"]["items"]
    if len(items) != 1:
        return None
    item = items[0]
    types = item.get("types")
    data = item.get("data") or {}
    if not types:
        return None
    # Only the primary type can be read without resolving slow rich representations on iOS.
    first = types[0]
    if first not in TEXT_TYPES and first not in IMAGE_TYPES:
        return None
    entry = data.get(first, {})
    if not isinstance(entry, dict):
        return None
    limit = MAX_TEXT if first in TEXT_TYPES else MAX_IMAGE
    size = entry.get("size")
    if isinstance(size, int) and size > limit:
        return None
    return first, entry.get("data")


def decoded_image(raw, fmt):
    """Validate dimensions before decoding and encode platform-neutral clipboard formats."""
    signature = b"\x89PNG\r\n\x1a\n" if fmt == b"png" else b"\xff\xd8\xff"
    if not raw.startswith(signature):
        return None
    buf = QBuffer()
    buf.setData(raw)
    if not buf.open(QIODevice.OpenModeFlag.ReadOnly):
        return None
    reader = QImageReader(buf, fmt)
    reader.setAutoDetectImageFormat(False)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isEmpty() or size.width() * size.height() > MAX_PIXELS:
        return None
    image = reader.read()
    if image.isNull() or image.width() * image.height() > MAX_PIXELS:
        return None
    # A BMP file starts with a 14-byte BITMAPFILEHEADER. CF_DIB starts after it.
    bmp = QByteArray()
    out = QBuffer(bmp)
    if not out.open(QIODevice.OpenModeFlag.WriteOnly) or not image.save(out, "BMP"):
        return None
    dib = bytes(bmp)[14:]
    if not dib:
        return None
    encoded = QByteArray()
    dest = QBuffer(encoded)
    png = b""
    if dest.open(QIODevice.OpenModeFlag.WriteOnly) and image.save(dest, "PNG") and len(encoded) <= MAX_IMAGE:
        png = bytes(encoded)
    return dib, png


async def make_copy(snapshot, scope, sequence, started):
    item = public_item(snapshot)
    if not item:
        return None
    uti, data = item
    if uti in TEXT_TYPES:
        if isinstance(data, str):
            data = data.encode("utf-8")
        if not isinstance(data, bytes) or not 0 < len(data) <= MAX_TEXT:
            return None
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return None
        if "\x00" in text or text == "\ufffc":
            return None
        if uti == "public.url" and not text.lower().startswith(("https://", "http://")):
            return None
        text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
        return Copy(scope, sequence, started, text=text)
    if isinstance(data, bytes) and 0 < len(data) <= MAX_IMAGE:
        image = await asyncio.to_thread(decoded_image, data, IMAGE_TYPES[uti])
        if image:
            return Copy(scope, sequence, started, dib=image[0], png=image[1])
    return None


def publish(copy, hwnd):
    """Publish only if the PC clipboard has not changed since the iPhone copy began."""
    if sys.platform in {"darwin", "linux"}:
        if not copy.sequence or clipboard_sequence() != copy.sequence or not (copy.text or copy.png):
            return False
        mime = QMimeData()
        if copy.text:
            mime.setText(copy.text.replace("\r\n", "\n").replace("\r", "\n"))
        else:
            mime.setData("image/png", QByteArray(copy.png))
        QGuiApplication.clipboard().setMimeData(mime)
        return True
    if winclip is None:
        return False
    exclude = winclip.RegisterClipboardFormat("ExcludeClipboardContentFromMonitorProcessing")
    png = winclip.RegisterClipboardFormat("PNG") if copy.png else None
    if not exclude or not (copy.text or copy.dib):
        return False
    winclip.OpenClipboard(hwnd)
    try:
        if not copy.sequence or winclip.GetClipboardSequenceNumber() != copy.sequence:
            return False
        winclip.EmptyClipboard()
        winclip.SetClipboardData(exclude, b"\x00" * 4)
        if copy.text:
            winclip.SetClipboardText(copy.text, winclip.CF_UNICODETEXT)
        else:
            winclip.SetClipboardData(winclip.CF_DIB, copy.dib)
            if png:
                winclip.SetClipboardData(png, copy.png)
        return True
    finally:
        winclip.CloseClipboard()


def publish_screenshot(data: bytes, hwnd: int, sequence: int, valid: Callable[[], bool]) -> bool:
    """Publish a captured PNG only if the clipboard still matches the request snapshot."""
    if not sequence or not valid():
        return False
    if sys.platform in {"darwin", "linux"}:
        if clipboard_sequence() != sequence:
            return False
        image = decoded_image(data, b"png")
        if not image or not image[1]:
            return False
        mime = QMimeData()
        mime.setData("image/png", QByteArray(image[1]))
        if not valid() or clipboard_sequence() != sequence:
            return False
        QGuiApplication.clipboard().setMimeData(mime)
        return True
    if winclip is None:
        return False
    image = decoded_image(data, b"png")
    if not image:
        return False
    item = Copy((), sequence, time.monotonic(), dib=image[0], png=image[1])
    for delay in (0, 0.045, 0.045, 0.045):
        if delay:
            time.sleep(delay)
        if not valid():
            return False
        try:
            return publish(item, hwnd)
        except winclip.error as exc:
            # Retry only a busy clipboard, never a partially completed write.
            if exc.funcname != "OpenClipboard":
                raise
    return False


class Receiver:
    """A session-scoped listener. Entering a new scope takes a metadata-only baseline."""

    def __init__(self, rsd, cover, token, deliver, warn):
        self.rsd = rsd
        self.cover = cover
        self.token = token
        self.deliver = deliver
        self.warn = warn
        self.changed = asyncio.Event()
        self.ready = asyncio.Event()
        self.ready.set()
        self.writes = 0
        self.last = None
        self.latest = None

    def scope(self):
        token = self.token()
        if token is not None and self.cover.visible is False and self.cover.awake and not self.cover.standby:
            return token, self.cover.revision
        return None

    async def write(self, request):
        # The input worker serializes all writes, including temporary IME values and restoration.
        # Never delay typing behind an incoming image. An overlapping read is discarded instead.
        self.writes += 1
        self.ready.clear()
        self.last = None
        try:
            reply = await request
            self.last = clip_revision(reply)
            return reply
        finally:
            self.ready.set()

    async def read(self, scope, *, baseline=False):
        if (winclip is None and sys.platform not in {"darwin", "linux"}) or self.scope() != scope or scope is None:
            return
        started = time.monotonic()
        sequence = 0 if baseline else clipboard_sequence()
        await self.ready.wait()
        writes = self.writes

        def current():
            return self.scope() == scope and self.writes == writes

        if not current():
            return
        async with PasteboardService(self.rsd) as pb:
            if not current():
                return
            header = await pb.get(data_policy=POLICY_ALL_PROMISED)
            if not current():
                return
            previous, self.last = self.last, clip_revision(header)
            if baseline or not sequence or self.last is None or previous is None or previous == self.last:
                return
            if not public_item(header):
                return
            snapshot = await pb.get(data_policy=POLICY_PROMISE_SECONDARY)
            if not current() or clip_revision(snapshot) != self.last:
                return
        item = await make_copy(snapshot, scope, sequence, started)
        if item is not None and current():
            self.latest = started
            self.deliver(item)

    async def listen(self, scope):
        async with NotificationProxyService(self.rsd) as notifications:
            async with asyncio.timeout(5):
                await notifications.notify_register_dispatch(PASTEBOARD_CHANGED_NOTIFICATION)
                await self.read(scope, baseline=True)
            async for notification in notifications.receive_notification():
                if self.scope() != scope:
                    return
                if notification.get("Name") == PASTEBOARD_CHANGED_NOTIFICATION:
                    async with asyncio.timeout(5):
                        await self.read(scope)

    async def run(self):
        # Never make clipboard availability a condition for keeping the video stream alive.
        self.cover.on_change = self.changed.set
        notified = None
        try:
            while True:
                self.changed.clear()
                scope = self.scope()
                if scope is None:
                    await self.changed.wait()
                    continue
                listener = asyncio.create_task(self.listen(scope))
                changed = asyncio.create_task(self.changed.wait())
                try:
                    await asyncio.wait((listener, changed), return_when=asyncio.FIRST_COMPLETED)
                finally:
                    listener.cancel()
                    changed.cancel()
                    await asyncio.gather(listener, changed, return_exceptions=True)
                if self.scope() == scope and not self.changed.is_set():
                    if notified != scope:
                        self.warn(scope)
                        notified = scope
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(self.changed.wait(), 3)
        finally:
            self.cover.on_change = None
