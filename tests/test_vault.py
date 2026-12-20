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

    def test_batch_import(self):
        files = [self.dir / "one.txt", self.dir / "ő żółć.txt"]
        for p in files:
            p.write_bytes(p.name.encode())
        ids = self.v.import_files(files)
        self.assertEqual(len(ids), 2)
        self.v.close()
        self.v = Vault.open(self.path, PASSWORD)
        self.assertEqual([self.v.items[i]["name"] for i in ids], [p.name for p in files])

    def test_batch_import_failure_is_atomic(self):
        p = self.dir / "one.txt"
        p.write_bytes(b"one")
        raw = self.path.read_bytes()
        with self.assertRaises(FileNotFoundError):
            self.v.import_files([p, self.dir / "missing"])
        self.assertEqual(self.v.items, {})
        self.assertEqual(self.path.read_bytes(), raw)

    def test_batch_size_limit_is_atomic(self):
        p = self.dir / "one.txt"
        p.write_bytes(b"one" * 100)
        raw = self.path.read_bytes()
        with patch("vault.MAX_CONTAINER", 800):
            with self.assertRaisesRegex(VaultError, "size"):
                self.v.import_files([p, p])
        self.assertEqual(self.v.items, {})
        self.assertEqual(self.path.read_bytes(), raw)

    def test_password_change(self):
        p = self.dir / "one.txt"
        p.write_bytes(b"one")
        ident = self.v.import_file(p)
        previous_salt = self.v.salt
        new = "a different long passphrase"
        self.v.change_password(PASSWORD, new)
        self.assertNotEqual(self.v.salt, previous_salt)
        self.v.close()
        with self.assertRaisesRegex(VaultError, "authentication"):
            Vault.open(self.path, PASSWORD)
        self.v = Vault.open(self.path, new)
        self.assertIn(ident, self.v.items)

    def test_password_change_requires_old_password(self):
        raw = self.path.read_bytes()
        with self.assertRaisesRegex(VaultError, "authentication"):
            self.v.change_password("invalid old", "a different long passphrase")
        self.assertEqual(raw, self.path.read_bytes())

    def test_password_change_rollback(self):
        raw, key, salt = self.path.read_bytes(), self.v.key, self.v.salt
        with patch("vault.atomic_write", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.v.change_password(PASSWORD, "a different long passphrase")
        self.assertEqual((self.v.key, self.v.salt, self.path.read_bytes()), (key, salt, raw))

    def test_restore_backup_no_overwrite_and_authentication(self):
        backup = self.dir / "backup.psafe"
        dest = self.dir / "restored.psafe"
        self.v.backup(backup)
        with self.assertRaisesRegex(VaultError, "authentication"):
            Vault.restore_backup(backup, dest, "incorrect password")
        self.assertFalse(dest.exists())
        Vault.restore_backup(backup, dest, PASSWORD)
        self.assertEqual(dest.read_bytes(), backup.read_bytes())
        with self.assertRaises(FileExistsError):
            Vault.restore_backup(backup, dest, PASSWORD)

    def test_old_backup_requires_old_password_after_rotation(self):
        backup = self.dir / "backup.psafe"
        self.v.backup(backup)
        self.v.change_password(PASSWORD, "a different long passphrase")
        old = Vault.open(backup, PASSWORD)
        old.close()
        with self.assertRaisesRegex(VaultError, "authentication"):
            Vault.open(backup, "a different long passphrase")

    def test_same_password_rejected(self):
        with self.assertRaisesRegex(VaultError, "same_password"):
            self.v.change_password(PASSWORD, PASSWORD)

    def test_empty_batch_no_rewrite(self):
        raw = self.path.read_bytes()
        self.assertEqual(self.v.import_files([]), [])
        self.assertEqual(self.path.read_bytes(), raw)

if __name__ == "__main__":
    unittest.main()
