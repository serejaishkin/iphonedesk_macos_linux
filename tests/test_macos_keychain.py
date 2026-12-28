"""The macOS record envelope authenticates metadata and fails closed."""

import ctypes
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from iphonedesk.platform.macos import keychain


class MacKeychainEnvelopeTests(unittest.TestCase):
    def test_round_trip_and_metadata_binding(self):
        with patch.object(keychain, "_get_key", return_value=b"k" * 32):
            sealed = keychain.protect(b"pairing secret", "iPhoneDesk Wi-Fi v1", b"device")
            label, raw = keychain.unprotect(sealed, b"device")
        self.assertEqual(label, "iPhoneDesk Wi-Fi v1")
        self.assertEqual(raw, b"pairing secret")

    def test_wrong_entropy_is_rejected(self):
        with patch.object(keychain, "_get_key", return_value=b"k" * 32):
            sealed = keychain.protect(b"pairing secret", "iPhoneDesk Wi-Fi v1", b"device")
            with self.assertRaises(keychain.SecureStorageError):
                keychain.unprotect(sealed, b"another-device")

    def test_tampering_is_rejected(self):
        with patch.object(keychain, "_get_key", return_value=b"k" * 32):
            sealed = keychain.protect(b"pairing secret", "iPhoneDesk Wi-Fi v1", b"device")
            damaged = sealed[:-1] + bytes([sealed[-1] ^ 1])
            with self.assertRaises(keychain.SecureStorageError):
                keychain.unprotect(damaged, b"device")

    def test_unknown_format_is_rejected(self):
        with self.assertRaises(keychain.SecureStorageError):
            keychain.unprotect(b"not-a-record", b"device")

    @staticmethod
    def _fake_security(find, add=None):
        return SimpleNamespace(
            SecKeychainFindGenericPassword=Mock(side_effect=find),
            SecKeychainAddGenericPassword=Mock(side_effect=add),
            SecKeychainItemFreeContent=Mock(return_value=0),
        )

    @staticmethod
    def _write_out_parameters(args, key):
        buffer = ctypes.create_string_buffer(key)
        ctypes.cast(args[-3], ctypes.POINTER(ctypes.c_uint32))[0] = len(key)
        ctypes.cast(args[-2], ctypes.POINTER(ctypes.c_void_p))[0] = (
            ctypes.cast(buffer, ctypes.c_void_p).value
        )
        return buffer

    def test_existing_key_is_read_and_content_is_freed(self):
        key = b"R" * 32
        buffers = []

        def find(*args):
            buffers.append(self._write_out_parameters(args, key))
            return 0

        lib = self._fake_security(find)
        with patch.object(keychain.ctypes, "CDLL", return_value=lib):
            self.assertEqual(keychain._get_key(), key)
        lib.SecKeychainItemFreeContent.assert_called_once()

    def test_missing_key_is_created(self):
        key = b"N" * 32
        lib = self._fake_security(lambda *_: -25300, lambda *_: 0)
        with (
            patch.object(keychain.ctypes, "CDLL", return_value=lib),
            patch.object(keychain.secrets, "token_bytes", return_value=key),
        ):
            self.assertEqual(keychain._get_key(), key)
        args = lib.SecKeychainAddGenericPassword.call_args.args
        self.assertEqual(args[5], 32)
        self.assertIsNone(args[7])

    def test_duplicate_insert_race_reads_the_winning_key(self):
        key = b"W" * 32
        calls = 0
        buffers = []

        def find(*args):
            nonlocal calls
            calls += 1
            if calls == 1:
                return -25300
            buffers.append(self._write_out_parameters(args, key))
            return 0

        lib = self._fake_security(find, lambda *_: -25299)
        with (
            patch.object(keychain.ctypes, "CDLL", return_value=lib),
            patch.object(keychain.secrets, "token_bytes", return_value=b"L" * 32),
        ):
            self.assertEqual(keychain._get_key(), key)
        self.assertEqual(calls, 2)
        lib.SecKeychainItemFreeContent.assert_called_once()


if __name__ == "__main__":
    unittest.main()
