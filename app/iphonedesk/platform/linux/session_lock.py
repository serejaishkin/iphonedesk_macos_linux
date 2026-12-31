"""D-Bus screen-lock monitor for Linux desktop sessions."""

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

_SERVICES = (
    ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver"),
    ("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver"),
)


class SessionLockMonitor(QObject):
    """Observe KDE/freedesktop or GNOME screen-lock notifications."""

    locked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bus = QDBusConnection.sessionBus()
        self._subscriptions = []
        self._started = False

    @Slot(bool)
    def _active_changed(self, active):
        if active:
            self.locked.emit()

    def start(self):
        if self._started:
            return True
        if not self._bus.isConnected():
            return False

        for service, path, interface in _SERVICES:
            proxy = QDBusInterface(service, path, interface, self._bus)
            if not proxy.isValid():
                continue
            reply = proxy.call("GetActive")
            if reply.type() != QDBusMessage.MessageType.ReplyMessage:
                continue
            args = reply.arguments()
            if len(args) != 1 or not isinstance(args[0], bool):
                continue
            slot = "_active_changed(bool)"
            if not self._bus.connect(service, path, interface, "ActiveChanged", self, slot):
                continue
            self._subscriptions.append((service, path, interface, slot))
            if args[0]:
                self.locked.emit()

        self._started = bool(self._subscriptions)
        return self._started

    def stop(self):
        for service, path, interface, slot in self._subscriptions:
            self._bus.disconnect(service, path, interface, "ActiveChanged", self, slot)
        self._subscriptions.clear()
        self._started = False
