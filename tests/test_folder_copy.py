"""Scoped encrypted transfer without plaintext staging."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from operations import Cancelled
from transfers import copy_encrypted_folder
from vault import VaultError
from vault2 import ChunkVault, CHUNK

PASSWORD = "synthetic source passphrase"
NEW = "synthetic different copy passphrase"


class FolderCopyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.target = self.base/"copy.psafe2"
        self.v = ChunkVault.create(self.base/"source.psafe2",PASSWORD)
        self.addCleanup(lambda: self.v.close() if self.v.key is not None else None)
        source = self.base/"PrivatePackage"
        (source/"profile").mkdir(parents=True)
        self.data = b"secret-profile-marker" * (CHUNK//10)
        (source/"profile"/"private.cfg").write_bytes(self.data)
        (source/"empty").touch()
        self.ids = self.v.import_folder(source)
        other = self.base/"unrelated.txt"
        other.write_bytes(b"unrelated secret")
        self.other = self.v.import_file(other)

    def test_scoped_rekey_roundtrip_source_untouched(self):
        before = dict(self.v.items)
        old_id = self.v.vid
        old_key = self.v.key
        copy_encrypted_folder(self.v,self.ids[0],self.target,PASSWORD,NEW)
        self.assertEqual(self.v.items,before)
        self.v.verify()
        raw = self.target.read_bytes()
        for marker in (b"secret-profile-marker",b"private.cfg",b"PrivatePackage",b"unrelated secret"):
            self.assertNotIn(marker,raw)
        with self.assertRaisesRegex(VaultError,"authentication"):
            ChunkVault.open(self.target,PASSWORD)
        check = ChunkVault.open(self.target,NEW)
        try:
            self.assertNotEqual(check.vid,old_id)
            self.assertNotEqual(check.key,old_key)
            self.assertTrue(set(check.items).isdisjoint(before))
            self.assertEqual(len(check.items),2)
            check.verify()
            out = check.export_tree(self.base)
            self.assertEqual((out/"PrivatePackage/profile/private.cfg").read_bytes(),self.data)
            self.assertEqual((out/"PrivatePackage/empty").read_bytes(),b"")
            self.assertFalse((out/"unrelated.txt").exists())
        finally:
            check.close()

    def test_wrong_password_and_same_password(self):
        for old,new,error in ((NEW,PASSWORD,"authentication"),(PASSWORD,PASSWORD,"same_password"),(PASSWORD,"short","password_length")):
            with self.subTest(error=error):
                with self.assertRaisesRegex(VaultError,error):
                    copy_encrypted_folder(self.v,self.ids[0],self.target,old,new)
                self.assertFalse(self.target.exists())

    def test_existing_destination_not_replaced(self):
        self.target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            copy_encrypted_folder(self.v,self.ids[0],self.target,PASSWORD,NEW)
        self.assertEqual(self.target.read_bytes(),b"keep")

    def test_root_entry_refused(self):
        with self.assertRaisesRegex(VaultError,"select_folder"):
            copy_encrypted_folder(self.v,self.other,self.target,PASSWORD,NEW)
        self.assertFalse(self.target.exists())

    def test_cancel_keeps_source_and_no_staging(self):
        before = dict(self.v.items)
        with patch("transfers.seal",side_effect=Cancelled):
            with self.assertRaises(Cancelled):
                copy_encrypted_folder(self.v,self.ids[0],self.target,PASSWORD,NEW)
        self.assertEqual(self.v.items,before)
        self.assertFalse(self.target.exists())
        self.assertEqual(list(self.base.glob(".paker-folder-copy-*")),[])
        self.v.verify()

    def test_tampered_source_refused(self):
        with self.v.db:
            self.v.db.execute("DELETE FROM chunks WHERE fid=?",(self.other,))
        with self.assertRaisesRegex(VaultError,"authentication"):
            copy_encrypted_folder(self.v,self.ids[0],self.target,PASSWORD,NEW)
        self.assertFalse(self.target.exists())
