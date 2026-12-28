"""Platform facade imports without pywin32 on non-Windows systems."""

import importlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from support import local_data_dir


class PlatformImportTests(unittest.TestCase):
    def test_taskbar_facade_does_not_import_windows_implementation(self):
        if sys.platform == "win32":
            self.skipTest("Windows implementation is expected on Windows")
        sys.modules.pop("iphonedesk.ui.taskbar", None)
        with patch.dict(sys.modules, {"pythoncom": None, "pywintypes": None, "win32process": None}):
            module = importlib.import_module("iphonedesk.ui.taskbar")
            self.assertEqual(module.RESTORE_MESSAGE, 0)
            self.assertTrue(callable(module.WindowIdentity))

    def test_startup_facade_does_not_import_windows_shell(self):
        if sys.platform == "win32":
            self.skipTest("Windows implementation is expected on Windows")
        sys.modules.pop("iphonedesk.ui.startup", None)
        with patch.dict(sys.modules, {"win32com": None}):
            module = importlib.import_module("iphonedesk.ui.startup")
            self.assertFalse(module.setting())
            menu, window = Mock(), Mock()
            self.assertIsNone(module.add_action(menu, window))
            menu.addAction.assert_not_called()

    def test_platform_data_directories_follow_os_conventions(self):
        home = Path("/home/tester")
        self.assertEqual(
            local_data_dir("darwin", {}, home),
            home / "Library" / "Application Support" / "iPhoneDesk",
        )
        self.assertEqual(
            local_data_dir("linux", {}, home),
            home / ".local" / "share" / "iPhoneDesk",
        )
        self.assertEqual(
            local_data_dir("linux", {"XDG_DATA_HOME": "/var/tmp/data"}, home),
            Path("/var/tmp/data/iPhoneDesk"),
        )
        self.assertEqual(
            local_data_dir("win32", {"LOCALAPPDATA": "/mock/Users/test/AppData/Local"}, home),
            Path("/mock/Users/test/AppData/Local/iPhoneDesk"),
        )

    def test_desk_module_imports_without_windows_shell(self):
        if sys.platform == "win32":
            self.skipTest("Non-Windows import contract")
        importlib.import_module("desk")


if __name__ == "__main__":
    unittest.main()
