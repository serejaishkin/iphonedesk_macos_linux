"""macOS Wi-Fi trust storage integration without accessing the real login Keychain."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from iphonedesk.device import link, wifi_trust
from iphonedesk.device.wifi_trust import PEER_ALT_IRK_KEY
from iphonedesk.platform.macos import keychain
from iphonedesk.diagnostics import Code


class MacWifiTrustTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.serial = "00008020-001234567890001E"
        self.digest = link.device_hash(self.serial)
        self.host = Ed25519PrivateKey.generate()
        self.peer = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
        self.irk = bytes(range(16))
        self.host_id = str(uuid4()).upper()
        self.stack = (
            patch.object(wifi_trust.sys, "platform", "darwin"),
            patch.object(wifi_trust, "protect", keychain.protect),
            patch.object(wifi_trust, "unprotect", keychain.unprotect),
            patch.object(keychain, "_get_key", return_value=b"K" * 32),
        )
        for item in self.stack:
            item.start()
            self.addCleanup(item.stop)

    def test_record_uses_keychain_suffix_and_round_trips_through_atomic_save(self):
        sealed = wifi_trust.seal(
            self.serial, self.host_id, self.host, self.peer, self.irk
        )
        path = wifi_trust.record_path(self.directory, self.digest)
        self.assertEqual(path.suffix, ".keychain")
        self.assertFalse(path.exists())

        wifi_trust.save_usb(self.directory, self.serial, sealed)
        self.assertTrue(path.is_file())
        record = wifi_trust.load(self.directory, self.digest)
        self.assertEqual(record["peer_udid"], self.serial)
        self.assertEqual(record["host_identifier"], self.host_id)
        self.assertEqual(record["private_key"], self.host.private_bytes_raw())
        self.assertEqual(record["peer_public_key"], self.peer)
        self.assertEqual(record[PEER_ALT_IRK_KEY], self.irk)

    def test_record_rejects_tampering_and_wrong_device_digest(self):
        sealed = wifi_trust.seal(
            self.serial, self.host_id, self.host, self.peer, self.irk
        )
        path = wifi_trust.record_path(self.directory, self.digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(sealed[:-1] + bytes([sealed[-1] ^ 1]))
        with self.assertRaises(link.NotReady) as damaged:
            wifi_trust.load(self.directory, self.digest)
        self.assertEqual(damaged.exception.code, Code.PAIRING)

        path.write_bytes(sealed)
        with self.assertRaises(link.NotReady):
            wifi_trust.load(self.directory, link.device_hash("another-phone"))


if __name__ == "__main__":
    unittest.main()
