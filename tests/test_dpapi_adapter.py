"""The DPAPI adapter must be importable without Windows extensions."""

import builtins
import importlib
import sys
import unittest
from unittest.mock import Mock, patch

from iphonedesk.platform.windows import dpapi


class DpapiAdapterTests(unittest.TestCase):
    def test_module_import_does_not_load_windows_bindings(self):
        real_import = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name in {"pywintypes", "win32crypt"}:
                raise AssertionError("Windows binding imported eagerly")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=guarded):
            importlib.reload(dpapi)

    def test_missing_bindings_fail_closed(self):
        with patch.dict(sys.modules, {"pywintypes": None, "win32crypt": None}):
            with self.assertRaises(dpapi.SecureStorageError):
                dpapi.protect(b"secret", "label", b"entropy")
            with self.assertRaises(dpapi.SecureStorageError):
                dpapi.unprotect(b"ciphertext", b"entropy")

    def test_dpapi_arguments_preserve_user_scope_and_entropy(self):
        error_type = type("FakeWinError", (Exception,), {})
        pywintypes = Mock(error=error_type)
        win32crypt = Mock()
        win32crypt.CryptProtectData.return_value = b"protected"
        win32crypt.CryptUnprotectData.return_value = ("label", b"secret")
        with patch.dict(sys.modules, {"pywintypes": pywintypes, "win32crypt": win32crypt}):
            self.assertEqual(dpapi.protect(b"secret", "label", b"entropy"), b"protected")
            win32crypt.CryptProtectData.assert_called_once_with(
                b"secret", "label", b"entropy", None, None, 1
            )
            self.assertEqual(dpapi.unprotect(b"protected", b"entropy"), ("label", b"secret"))
            win32crypt.CryptUnprotectData.assert_called_once_with(
                b"protected", b"entropy", None, None, 1
            )


if __name__ == "__main__":
    unittest.main()
