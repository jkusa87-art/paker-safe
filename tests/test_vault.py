import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from vault import Vault, VaultError

PASSWORD = "a long experimental passphrase"

class VaultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.path = self.dir / "test.psafe"
        self.v = Vault.create(self.path, PASSWORD)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(lambda: self.v.close() if self.v.key is not None else None)

    def test_roundtrip_metadata_and_export(self):
        source = self.dir / "tajny-dokument.txt"
        source.write_bytes(b"private-secret-marker")
        ident = self.v.import_file(source)
        raw = self.path.read_bytes()
        self.assertNotIn(source.name.encode(), raw)
        self.assertNotIn(source.read_bytes(), raw)
        self.v.close()
        self.v = Vault.open(self.path, PASSWORD)
        dest = self.dir / "output.txt"
        self.v.export_file(ident, dest)
        self.assertEqual(source.read_bytes(), dest.read_bytes())
        with self.assertRaises(FileExistsError):
            self.v.export_file(ident, dest)

    def test_wrong_password(self):
        self.v.close()
        with self.assertRaisesRegex(VaultError, "authentication"):
            Vault.open(self.path, "incorrect password")
        self.v = Vault.open(self.path, PASSWORD)

    def test_tampering(self):
        self.v.close()
        raw = bytearray(self.path.read_bytes())
        raw[-1] ^= 1
        self.path.write_bytes(raw)
        with self.assertRaisesRegex(VaultError, "authentication"):
            Vault.open(self.path, PASSWORD)

    def test_truncated_header(self):
        self.v.close()
        self.path.write_bytes(b"PKSAFE")
        with self.assertRaisesRegex(VaultError, "format"):
            Vault.open(self.path, PASSWORD)

    def test_busy(self):
        with self.assertRaisesRegex(VaultError, "busy"):
            Vault.open(self.path, PASSWORD)

    def test_backup(self):
        target = self.dir / "backup.psafe"
        self.v.backup(target)
        self.assertEqual(target.read_bytes(), self.path.read_bytes())
        copy = Vault.open(target, PASSWORD)
        copy.close()

    def test_no_overwrite(self):
        self.v.close()
        raw = self.path.read_bytes()
        with self.assertRaisesRegex(VaultError, "exists"):
            Vault.create(self.path, PASSWORD)
        self.assertEqual(raw, self.path.read_bytes())

    def test_nonce_changes(self):
        before = self.path.read_bytes()
        self.v.save()
        after = self.path.read_bytes()
        self.assertNotEqual(before[23:35], after[23:35])

    def test_rollback_on_write_error(self):
        source = self.dir / "x"
        source.write_bytes(b"abc")
        before = self.path.read_bytes()
        with patch("vault.atomic_write", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.v.import_file(source)
        self.assertEqual(self.v.items, {})
        self.assertEqual(before, self.path.read_bytes())

    def test_external_change(self):
        self.path.write_bytes(self.path.read_bytes() + b"x")
        with self.assertRaisesRegex(VaultError, "conflict"):
            self.v.save()

    def test_size_cap(self):
        source = self.dir / "large"
        with source.open("wb") as f:
            f.truncate(16 * 1024 * 1024 + 1)
        with self.assertRaisesRegex(VaultError, "size"):
            self.v.import_file(source)

    def test_short_password(self):
        with self.assertRaisesRegex(VaultError, "password_length"):
            Vault.create(self.dir / "short.psafe", "short")

    def test_remove_persists(self):
        p = self.dir / "x"
        p.write_bytes(b"x")
        ident = self.v.import_file(p)
        self.v.remove(ident)
        self.v.close()
        self.v = Vault.open(self.path, PASSWORD)
        self.assertEqual(self.v.items, {})

    def test_external_app_shortcut(self):
        p = self.dir / "trusted.exe"
        p.write_bytes(b"test only; not executable")
        ident = self.v.add_app(p)
        self.assertEqual(self.v.items[ident]["kind"], "app")
        self.assertNotIn(str(p).encode(), self.path.read_bytes())
        self.v.close()
        self.v = Vault.open(self.path, PASSWORD)
        self.assertEqual(self.v.items[ident]["path"], str(p.resolve()))

    def test_locked(self):
        self.v.close()
        with self.assertRaisesRegex(VaultError, "locked"):
            self.v.save()

if __name__ == "__main__":
    unittest.main()
