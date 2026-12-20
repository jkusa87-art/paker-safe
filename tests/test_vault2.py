import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from vault import Vault, VaultError
from vault2 import ChunkVault, CHUNK, vault_type

PASSWORD = "a long experimental passphrase"
NEW = "a different secret passphrase"

class ChunkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.path = self.dir / "test.psafe2"
        self.v = ChunkVault.create(self.path, PASSWORD)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(lambda: self.v.close() if self.v.key is not None else None)

    def test_roundtrip_large_file(self):
        source = self.dir / "tajny.txt"
        block = (b"private-marker" * (CHUNK // 14 + 1))[:CHUNK]
        expected = hashlib.sha256()
        with source.open("wb") as f:
            for _ in range(70):
                f.write(block)
                expected.update(block)
        ident = self.v.import_file(source)
        self.assertEqual(self.v.items[ident]["size"], 70*CHUNK)
        self.v.close()
        self.assertGreater(self.path.stat().st_size, 64*CHUNK)
        with self.path.open("rb") as f:
            for raw in iter(lambda: f.read(CHUNK), b""):
                self.assertNotIn(b"tajny.txt", raw)
                self.assertNotIn(b"private-marker", raw)
        self.assertIs(vault_type(self.path), ChunkVault)
        self.v = ChunkVault.open(self.path, PASSWORD)
        self.v.verify()
        dest = self.dir / "out"
        self.v.export_file(ident, dest)
        with dest.open("rb") as f:
            self.assertEqual(hashlib.file_digest(f, "sha256").digest(), expected.digest())
        with self.assertRaises(FileExistsError):
            self.v.export_file(ident, dest)

    def test_folder_roundtrip(self):
        folder = self.dir / "documents"
        sub = folder / "nested"
        sub.mkdir(parents=True)
        (sub / "same.txt").write_bytes(b"nested")
        (folder / "same.txt").write_bytes(b"root")
        self.v.import_folder(folder)
        target = self.v.export_tree(self.dir)
        self.assertEqual((target / "documents/nested/same.txt").read_bytes(), b"nested")
        self.assertEqual((target / "documents/same.txt").read_bytes(), b"root")

    def test_empty_file(self):
        source = self.dir / "empty"
        source.touch()
        ident = self.v.import_file(source)
        dest = self.dir / "out"
        self.v.export_file(ident, dest)
        self.assertEqual(dest.read_bytes(), b"")
        self.v.verify()

    def test_wrong_password(self):
        self.v.close()
        with self.assertRaisesRegex(VaultError,"authentication"):
            ChunkVault.open(self.path, NEW)
        self.v = ChunkVault.open(self.path, PASSWORD)

    def test_chunk_tampering(self):
        p = self.dir / "x"
        p.write_bytes(b"hello")
        ident = self.v.import_file(p)
        with self.v.db:
            row = self.v.db.execute("SELECT blob FROM chunks WHERE fid=?",(ident,)).fetchone()[0]
            self.v.db.execute("UPDATE chunks SET blob=? WHERE fid=?",(row[:-1]+bytes([row[-1]^1]),ident))
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.v.verify()
        dest = self.dir / "out"
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.v.export_file(ident,dest)
        self.assertFalse(dest.exists())
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.v.backup(self.dir / "bad.psafe2")

    def test_chunk_swap(self):
        p = self.dir / "a"
        p.write_bytes(b"a" * CHUNK + b"b" * CHUNK)
        ident = self.v.import_file(p)
        with self.v.db:
            raw = self.v.db.execute("SELECT blob FROM chunks WHERE fid=? AND seq=0",(ident,)).fetchone()[0]
            self.v.db.execute("UPDATE chunks SET blob=? WHERE fid=? AND seq=1",(raw,ident))
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.v.verify()

    def test_deleted_chunk(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        ident = self.v.import_file(p)
        with self.v.db:
            self.v.db.execute("DELETE FROM chunks WHERE fid=?",(ident,))
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.v.verify()

    def test_batch_rollback(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        with self.assertRaises(FileNotFoundError):
            self.v.import_files([p,self.dir/"missing"])
        self.assertEqual(self.v.items,{})
        self.assertEqual(self.v.db.execute("SELECT count(*) FROM chunks").fetchone()[0],0)

    def test_backup_restore(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        ident = self.v.import_file(p)
        backup = self.dir / "backup.psafe2"
        restored = self.dir / "restored.psafe2"
        self.v.backup(backup)
        ChunkVault.restore_backup(backup, restored, PASSWORD)
        v = ChunkVault.open(restored, PASSWORD)
        try:
            v.verify()
            v.export_file(ident, self.dir / "out")
            self.assertEqual((self.dir/"out").read_bytes(),b"hello")
        finally:
            v.close()
        with self.assertRaises(FileExistsError):
            self.v.backup(backup)

    def test_rotate(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        ident = self.v.import_file(p)
        self.v.change_password(PASSWORD,NEW)
        self.v.close()
        with self.assertRaisesRegex(VaultError,"authentication"):
            ChunkVault.open(self.path,PASSWORD)
        self.v = ChunkVault.open(self.path,NEW)
        self.v.verify()
        self.v.export_file(ident,self.dir/"out")
        self.assertEqual((self.dir/"out").read_bytes(),b"hello")

    def test_rotation_rollback(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        self.v.import_file(p)
        with patch.object(self.v,"_encode",side_effect=OSError("test")):
            with self.assertRaises(OSError):
                self.v.change_password(PASSWORD,NEW)
        self.v.verify()
        self.v.close()
        self.v = ChunkVault.open(self.path,PASSWORD)
        self.v.verify()

    def test_duplicate_export(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        self.v.import_files([p,p])
        with self.assertRaisesRegex(VaultError,"duplicate_path"):
            self.v.export_tree(self.dir)

    def test_legacy_dispatch(self):
        p = self.dir / "legacy.psafe"
        v = Vault.create(p,PASSWORD)
        v.close()
        self.assertIs(vault_type(p),Vault)

    def test_remove_persists(self):
        p = self.dir / "a"
        p.write_bytes(b"hello")
        ident = self.v.import_file(p)
        self.v.remove(ident)
        self.v.close()
        self.v = ChunkVault.open(self.path,PASSWORD)
        self.assertEqual(self.v.items,{})
        self.v.verify()

    def test_busy_and_no_overwrite(self):
        with self.assertRaisesRegex(VaultError,"busy"):
            ChunkVault.open(self.path,PASSWORD)
        self.v.close()
        with self.assertRaises(FileExistsError):
            ChunkVault.create(self.path,PASSWORD)

if __name__ == "__main__":
    unittest.main()
