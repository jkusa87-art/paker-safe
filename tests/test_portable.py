"""Encrypted Portable folder copy and scoped export; no executable is launched."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from operations import Cancelled
from vault import VaultError
from vault2 import ChunkVault


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.v = ChunkVault.create(self.base/"private.psafe2", "synthetic testing passphrase")
        self.addCleanup(lambda: self.v.close() if self.v.key is not None else None)
        self.src = self.base/"portable"
        (self.src/"profile").mkdir(parents=True)
        (self.src/"app.exe").write_bytes(b"synthetic executable not runnable")
        (self.src/"profile"/"private.ini").write_bytes(b"private-portable-marker")

    def test_roundtrip_scopes_export_and_preserves_original(self):
        ids = self.v.import_portable(self.src, "Browser")
        other = self.base/"unrelated.txt"
        other.write_bytes(b"unrelated secret")
        self.v.import_file(other)
        self.assertEqual(len(ids),2)
        self.v.close()
        self.assertNotIn(b"private-portable-marker",self.v.path.read_bytes())
        self.assertNotIn(b"private.ini",self.v.path.read_bytes())
        self.v = ChunkVault.open(self.v.path,"synthetic testing passphrase")
        dest = self.v.export_folder(ids[0],self.base)
        self.assertEqual((dest/"Browser/app.exe").read_bytes(),(self.src/"app.exe").read_bytes())
        self.assertEqual((dest/"Browser/profile/private.ini").read_bytes(),b"private-portable-marker")
        self.assertFalse((dest/"unrelated.txt").exists())
        self.assertTrue((self.src/"profile/private.ini").exists())

    def test_duplicate_label_case_insensitive(self):
        self.v.import_portable(self.src,"Browser")
        before = dict(self.v.items)
        with self.assertRaisesRegex(VaultError,"duplicate_path"):
            self.v.import_portable(self.src,"BROWSER")
        self.assertEqual(self.v.items,before)

    def test_no_exe_or_invalid_label_rollback(self):
        (self.src/"app.exe").unlink()
        with self.assertRaisesRegex(VaultError,"exe"):
            self.v.import_portable(self.src,"Browser")
        with self.assertRaisesRegex(VaultError,"invalid_name"):
            self.v.import_portable(self.src,"../bad")
        self.assertEqual(self.v.items,{})

    def test_refuse_self_import(self):
        with self.assertRaisesRegex(VaultError,"self_import"):
            self.v.import_folder(self.base)
        with self.assertRaisesRegex(VaultError,"self_import"):
            self.v.import_file(self.v.path)
        self.assertEqual(self.v.items,{})

    def test_scope_rejects_root_file(self):
        ident = self.v.import_file(self.src/"app.exe")
        with self.assertRaisesRegex(VaultError,"select_folder"):
            self.v.export_folder(ident,self.base)

    def test_case_colliding_paths_rejected(self):
        paths, dirs = set(), {}
        self.v._validate_export_path(("Browser","One","a"),paths,dirs)
        with self.assertRaisesRegex(VaultError,"duplicate_path"):
            self.v._validate_export_path(("Browser","one","b"),paths,dirs)
        with self.assertRaisesRegex(VaultError,"duplicate_path"):
            self.v._validate_export_path(("Browser","One","A"),paths,dirs)

    def test_export_failure_removes_partial_output(self):
        ids = self.v.import_portable(self.src,"Browser")
        original = self.v.export_file
        calls = 0
        def fail_second(ident,target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise Cancelled("cancelled")
            return original(ident,target)
        with patch.object(self.v,"export_file",side_effect=fail_second):
            with self.assertRaises(Cancelled):
                self.v.export_folder(ids[0],self.base)
        self.assertEqual(list(self.base.glob("Paker-export-*")),[])
        self.v.verify()

    def test_portable_import_cancel_rolls_back(self):
        with patch.object(self.v,"_save",side_effect=Cancelled):
            with self.assertRaises(Cancelled):
                self.v.import_portable(self.src,"Browser")
        self.assertEqual(self.v.items,{})
        self.assertEqual(self.v.db.execute("SELECT count(*) FROM chunks").fetchone()[0],0)
