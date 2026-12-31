"""Linux screen-lock observer using systemd-logind with desktop fallbacks."""

import os

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage, QDBusVariant

_LOGIND = ("org.freedesktop.login1", "/org/freedesktop/login1")
_PROPERTIES = "org.freedesktop.DBus.Properties"
_SESSION = "org.freedesktop.login1.Session"
_SCREENSAVERS = (
    ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver"),
    ("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver"),
)


def _unwrap(value):
    while isinstance(value, QDBusVariant):
        value = value.variant()
    return value


class SessionLockMonitor(QObject):
    """Emit locked when logind or the desktop reports a locked screen."""

    locked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._system_bus = QDBusConnection.systemBus()
        self._session_bus = QDBusConnection.sessionBus()
        self._subscriptions = []
        self._started = False
        self._session_path = ""

    def _subscribe(self, bus, service, path, interface, signal, slot):
        if not bus.connect(service, path, interface, signal, self, slot):
            return False
        self._subscriptions.append((bus, service, path, interface, signal, slot))
        return True

    def _start_logind(self):
        if not self._system_bus.isConnected():
            return False
        manager = QDBusInterface(
            _LOGIND[0], _LOGIND[1], "org.freedesktop.login1.Manager", self._system_bus
        )
        if not manager.isValid():
            return False
        reply = manager.call("GetSessionByPID", os.getpid())
        if reply.type() != QDBusMessage.MessageType.ReplyMessage or len(reply.arguments()) != 1:
            return False
        self._session_path = str(reply.arguments()[0])
        if not self._session_path.startswith("/org/freedesktop/login1/session/"):
            return False

        self._subscribe(
            self._system_bus, _LOGIND[0], _LOGIND[1], "org.freedesktop.login1.Manager",
            "PrepareForSleep", "_prepare_for_sleep(bool)",
        )
        if not self._subscribe(
            self._system_bus, _LOGIND[0], self._session_path, _PROPERTIES,
            "PropertiesChanged", "_properties_changed(QString,QVariantMap,QStringList)",
        ):
            return False

        properties = QDBusInterface(_LOGIND[0], self._session_path, _PROPERTIES, self._system_bus)
        state = properties.call("Get", _SESSION, "LockedHint")
        if state.type() != QDBusMessage.MessageType.ReplyMessage or len(state.arguments()) != 1:
            self.stop()
            return False
        locked = _unwrap(state.arguments()[0])
        if not isinstance(locked, bool):
            self.stop()
            return False
        if locked:
            self.locked.emit()
        return True

    @Slot(bool)
    def _prepare_for_sleep(self, preparing):
        if preparing:
            self.locked.emit()

    @Slot(str, "QVariantMap", "QStringList")
    def _properties_changed(self, interface, changed, invalidated):
        if interface != _SESSION or "LockedHint" not in changed:
            return
        if _unwrap(changed["LockedHint"]) is True:
            self.locked.emit()

    @Slot(bool)
    def _active_changed(self, active):
        if active:
            self.locked.emit()

    def _start_screensaver_fallback(self):
        if not self._session_bus.isConnected():
            return False
        before = len(self._subscriptions)
        for service, path, interface in _SCREENSAVERS:
            proxy = QDBusInterface(service, path, interface, self._session_bus)
            if not proxy.isValid():
                continue
            reply = proxy.call("GetActive")
            if reply.type() != QDBusMessage.MessageType.ReplyMessage:
                continue
            args = reply.arguments()
            if len(args) != 1 or not isinstance(args[0], bool):
                continue
            if self._subscribe(
                self._session_bus, service, path, interface,
                "ActiveChanged", "_active_changed(bool)",
            ) and args[0]:
                self.locked.emit()
        return len(self._subscriptions) > before

    def start(self):
        if self._started:
            return True
        logind_ready = self._start_logind()
        if not logind_ready:
            self.stop()
        screensaver_ready = self._start_screensaver_fallback()
        self._started = logind_ready or screensaver_ready
        return self._started

    def stop(self):
        for bus, service, path, interface, signal, slot in self._subscriptions:
            bus.disconnect(service, path, interface, signal, self, slot)
        self._subscriptions.clear()
        self._session_path = ""
        self._started = False
