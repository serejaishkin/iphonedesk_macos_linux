"""Platform-neutral facade for native taskbar integration."""
import sys

APP_ID = "HanChangHun.iPhoneDesk"
TITLE = "iPhoneDesk"
LINK = "iPhoneDesk.lnk"
RESTORE_MESSAGE = 0

if sys.platform == "win32":
    from iphonedesk.ui.taskbar_windows import (
        APP_ID, TITLE, LINK, RESTORE_MESSAGE, WindowIdentity,
        registered, legacy_shortcut, start_menu_shortcut,
        retire_legacy_shortcut, shortcut,
    )
else:
    class WindowIdentity:
        def __init__(self, hwnd):
            raise RuntimeError("Windows taskbar integration is unavailable")

    def registered(path, exe):
        return False

    def legacy_shortcut(folder, home):
        return None

    def start_menu_shortcut(programs, home):
        raise RuntimeError("Windows shortcuts are unavailable")

    def retire_legacy_shortcut(programs, home):
        return None

    def shortcut(path, exe):
        raise RuntimeError("Windows shortcuts are unavailable")
