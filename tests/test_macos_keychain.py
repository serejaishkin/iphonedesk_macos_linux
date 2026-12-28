"""The macOS record envelope authenticates metadata and fails closed."""

import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
