import base64
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from transfers import migrate_legacy, create_snapshot
from vault import Vault, VaultError
from vault2 import ChunkVault

PASSWORD = "a long experimental passphrase"
NEW = "a different experimental passphrase"


class TransfersTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.source = self.dir / "original.psafe"
        self.target = self.dir / "converted.psafe2"

    def legacy(self, content=b"secret marker"):
        v = Vault.create(self.source, PASSWORD)
        p = self.dir / "private.txt"
        p.write_bytes(content)
        ident = v.import_file(p)
        return v, ident

    def test_migration_preserves_file_original_and_shortcut(self):
        data = b"secret marker" * 150000
        v, ident = self.legacy(data)
        exe = self.dir / "portable.exe"
        exe.write_bytes(b"not an executable")
        appid = v.add_app(exe)
        empty = self.dir / "zero"
        empty.touch()
        zero = v.import_file(empty)
        v.close()
        original = self.source.read_bytes()
        migrate_legacy(self.source,self.target,PASSWORD,NEW)
        self.assertEqual(self.source.read_bytes(),original)
        with self.assertRaisesRegex(VaultError,"authentication"):
            ChunkVault.open(self.target,PASSWORD)
        v2 = ChunkVault.open(self.target,NEW)
        try:
            self.assertEqual(v2.items[appid]["path"],str(exe.resolve()))
            self.assertEqual(v2.items[zero]["size"],0)
            out = self.dir / "out"
            v2.export_file(ident,out)
            self.assertEqual(out.read_bytes(),data)
            v2.verify()
        finally:
            v2.close()
        self.assertNotIn(b"secret marker",self.target.read_bytes())
        self.assertNotIn(b"private.txt",self.target.read_bytes())

    def test_migrate_no_overwrite(self):
        v,_=self.legacy()
        v.close()
        self.target.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            migrate_legacy(self.source,self.target,PASSWORD)
        self.assertEqual(self.target.read_bytes(),b"existing")

    def test_migrate_wrong_password_and_failure(self):
        v,_=self.legacy()
        v.close()
        original=self.source.read_bytes()
        with self.assertRaisesRegex(VaultError,"authentication"):
            migrate_legacy(self.source,self.target,NEW)
        self.assertFalse(self.target.exists())
        with patch("transfers._checked_copy",side_effect=VaultError("authentication")):
            with self.assertRaisesRegex(VaultError,"authentication"):
                migrate_legacy(self.source,self.target,PASSWORD)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.source.read_bytes(),original)
        self.assertFalse(list(self.dir.glob(".paker-migrate-*")))

    def test_migration_invalid_legacy_filename(self):
        v,_=self.legacy()
        # Simulate authenticated old format from a system permitting this name.
        v._add({"kind":"file","name":"CON","data":base64.b64encode(b"a").decode()})
        v.close()
        with self.assertRaisesRegex(VaultError,"invalid_name"):
            migrate_legacy(self.source,self.target,PASSWORD)
        self.assertFalse(self.target.exists())

    def test_versioned_snapshot_legacy(self):
        v,ident=self.legacy()
        try:
            first = create_snapshot(v,self.dir,PASSWORD)
            second = create_snapshot(v,self.dir,PASSWORD)
            self.assertNotEqual(first,second)
            self.assertNotIn("original",first.name)
            self.assertEqual(first.read_bytes(),second.read_bytes())
            with self.assertRaisesRegex(VaultError,"authentication"):
                create_snapshot(v,self.dir,NEW)
        finally:
            v.close()
        clone=Vault.open(first,PASSWORD)
        try:
            self.assertIn(ident,clone.items)
        finally:
            clone.close()
        self.assertEqual(len(list(self.dir.glob("PakerSafe-*.psafe"))),2)

    def test_snapshot_v2_integrity_and_versions(self):
        v=ChunkVault.create(self.target,PASSWORD)
        p=self.dir/"document"
        p.write_bytes(b"first")
        ident=v.import_file(p)
        try:
            first=create_snapshot(v,self.dir,PASSWORD)
            v.remove(ident)
            p.write_bytes(b"second")
            ident2=v.import_file(p)
            second=create_snapshot(v,self.dir,PASSWORD)
            self.assertNotEqual(first,second)
            a=ChunkVault.open(first,PASSWORD)
            try:
                a.verify()
                self.assertIn(ident,a.items)
                self.assertNotIn(ident2,a.items)
            finally:
                a.close()
            b=ChunkVault.open(second,PASSWORD)
            try:
                b.verify()
                self.assertIn(ident2,b.items)
                self.assertNotIn(ident,b.items)
            finally:
                b.close()
            self.assertFalse(list(self.dir.glob(".paker-snapshot-*")))
        finally:
            v.close()

    def test_snapshot_rejects_corruption_and_no_publish_on_failure(self):
        v=ChunkVault.create(self.target,PASSWORD)
        p=self.dir/"doc"
        p.write_bytes(b"data")
        ident=v.import_file(p)
        try:
            with patch("transfers._checked_copy",side_effect=VaultError("authentication")):
                with self.assertRaisesRegex(VaultError,"authentication"):
                    create_snapshot(v,self.dir,PASSWORD)
            with v.db:
                v.db.execute("DELETE FROM chunks WHERE fid=?",(ident,))
            with self.assertRaisesRegex(VaultError,"authentication"):
                create_snapshot(v,self.dir,PASSWORD)
            self.assertFalse(list(self.dir.glob("PakerSafe-*.psafe2")))
            self.assertFalse(list(self.dir.glob(".paker-snapshot-*")))
        finally:
            v.close()

if __name__ == "__main__":
    unittest.main()
