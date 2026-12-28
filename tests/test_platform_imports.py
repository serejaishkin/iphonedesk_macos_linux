"""Platform facade imports without pywin32 on non-Windows systems."""
import importlib
import sys
import unittest
from unittest.mock import patch

class PlatformImportTests(unittest.TestCase):
    def test_taskbar_facade_does_not_import_windows_implementation(self):
        if sys.platform == "win32":
            self.skipTest("Windows implementation is expected on Windows")
        sys.modules.pop("iphonedesk.ui.taskbar", None)
        with patch.dict(sys.modules, {"pythoncom": None, "pywintypes": None, "win32process": None}):
            module = importlib.import_module("iphonedesk.ui.taskbar")
            self.assertEqual(module.RESTORE_MESSAGE, 0)
            self.assertTrue(callable(module.WindowIdentity))

    def test_desk_module_imports_without_windows_shell(self):
        if sys.platform == "win32":
            self.skipTest("Non-Windows import contract")
        importlib.import_module("desk")

if __name__ == "__main__":
    unittest.main()
