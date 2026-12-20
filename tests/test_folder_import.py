"""Transactional encrypted package import; no plaintext staging."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from operations import Cancelled
from transfers import copy_encrypted_folder, import_encrypted_folder, seal
from vault import VaultError
from vault2 import ChunkVault, CHUNK

SOURCE = "synthetic source passphrase"
PACKAGE = "independent package passphrase"
DEST = "synthetic destination passphrase"


class FolderImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.src = ChunkVault.create(self.base/"source.psafe2",SOURCE)
        self.addCleanup(lambda: self.src.close() if self.src.key is not None else None)
        directory = self.base/"Profile"
        (directory/"settings").mkdir(parents=True)
        self.data = b"secret-profile-marker" * (CHUNK//10)
        (directory/"settings"/"secret.ini").write_bytes(self.data)
        (directory/"empty").touch()
        self.ids = self.src.import_folder(directory)
        self.package = self.base/"package.psafe2"
        copy_encrypted_folder(self.src,self.ids[0],self.package,SOURCE,PACKAGE)
        self.v = ChunkVault.create(self.base/"dest.psafe2",DEST)
        self.addCleanup(lambda: self.v.close() if self.v.key is not None else None)
        existing = self.base/"existing.txt"
        existing.write_bytes(b"keep existing")
        self.existing = self.v.import_file(existing)

    def test_roundtrip_rekey_preserve_existing_and_source(self):
        before = hashlib.sha256(self.package.read_bytes()).digest()
        old = dict(self.v.items)
        ids = import_encrypted_folder(self.v,self.package,PACKAGE,"Imported")
        self.assertEqual(len(ids),2)
        self.assertEqual(self.v.items[self.existing],old[self.existing])
        self.assertEqual(hashlib.sha256(self.package.read_bytes()).digest(),before)
        self.v.close()
        self.v = ChunkVault.open(self.v.path,DEST)
        self.v.verify()
        raw = self.v.path.read_bytes()
        self.assertNotIn(b"secret-profile-marker",raw)
        self.assertNotIn(b"secret.ini",raw)
        out = self.v.export_tree(self.base)
        self.assertEqual((out/"Imported/settings/secret.ini").read_bytes(),self.data)
        self.assertEqual((out/"Imported/empty").read_bytes(),b"")
        self.assertEqual((out/"existing.txt").read_bytes(),b"keep existing")
        self.assertFalse((out/"Profile").exists())

    def test_duplicate_label_and_invalid_name(self):
        import_encrypted_folder(self.v,self.package,PACKAGE,"Imported")
        before = dict(self.v.items)
        for label,error in (("IMPORTED","duplicate_path"),("existing.txt","duplicate_path"),("../bad","invalid_name")):
            with self.subTest(label=label):
                with self.assertRaisesRegex(VaultError,error):
                    import_encrypted_folder(self.v,self.package,PACKAGE,label)
        self.assertEqual(self.v.items,before)

    def test_wrong_password_and_self_import(self):
        before = dict(self.v.items)
        for path,password,error in ((self.package,DEST,"authentication"),(self.v.path,DEST,"self_import")):
            with self.assertRaisesRegex(VaultError,error):
                import_encrypted_folder(self.v,path,password,"Imported")
        self.assertEqual(self.v.items,before)

    def test_reject_mixed_source(self):
        with self.subTest("root file"):
            p = self.base/"other.txt"
            p.touch()
            package = ChunkVault.open(self.package,PACKAGE)
            try:
                package.import_file(p)
            finally:
                package.close()
            with self.assertRaisesRegex(VaultError,"package_scope"):
                import_encrypted_folder(self.v,self.package,PACKAGE,"Imported")
        self.assertEqual(list(self.v.items),[self.existing])

    def test_cancel_after_first_chunk_rolls_back(self):
        before = dict(self.v.items)
        count = 0
        def fail_second(*args):
            nonlocal count
            count += 1
            if count == 2:
                raise Cancelled("cancelled")
            return seal(*args)
        with patch("transfers.seal",side_effect=fail_second):
            with self.assertRaises(Cancelled):
                import_encrypted_folder(self.v,self.package,PACKAGE,"Imported")
        self.assertEqual(count,2)
        self.assertEqual(self.v.items,before)
        self.v.close()
        self.v = ChunkVault.open(self.v.path,DEST)
        self.assertEqual(self.v.items,before)
        self.v.verify()

    def test_tampered_source_refused(self):
        package = ChunkVault.open(self.package,PACKAGE)
        try:
            with package.db:
                package.db.execute("DELETE FROM chunks")
        finally:
            package.close()
        with self.assertRaisesRegex(VaultError,"authentication"):
            import_encrypted_folder(self.v,self.package,PACKAGE,"Imported")
        self.assertEqual(list(self.v.items),[self.existing])
