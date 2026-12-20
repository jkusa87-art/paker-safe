"""Transactional organization inside the original PSafe2 format."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from operations import Cancelled
from vault import VaultError
from vault2 import ChunkVault


class OrganizeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.path = self.base/"test.psafe2"
        self.password = "synthetic passphrase for tests"
        self.v = ChunkVault.create(self.path,self.password)
        self.addCleanup(lambda: self.v.close() if self.v.key is not None else None)
        self.src = self.base/"source.txt"
        self.src.write_bytes(b"synthetic content")
        self.ident = self.v.import_file(self.src)

    def test_move_reopen_preserve_id_and_chunks(self):
        before = self.v.db.execute("SELECT blob FROM chunks WHERE fid=?",(self.ident,)).fetchall()
        self.assertTrue(self.v.relocate_file(self.ident,"Documents/2026/renamed.txt"))
        self.assertEqual(self.v.db.execute("SELECT blob FROM chunks WHERE fid=?",(self.ident,)).fetchall(),before)
        self.v.close()
        self.v = ChunkVault.open(self.path,self.password)
        self.assertEqual(self.v.items[self.ident]["folder"],["Documents","2026"])
        self.assertEqual(self.v.items[self.ident]["name"],"renamed.txt")
        self.v.verify()
        dest = self.v.export_tree(self.base)
        self.assertEqual((dest/"Documents/2026/renamed.txt").read_bytes(),self.src.read_bytes())
        self.assertTrue(self.src.exists())

    def test_noop_does_not_save(self):
        with patch.object(self.v,"_save") as save:
            self.assertFalse(self.v.relocate_file(self.ident,"source.txt"))
            save.assert_not_called()

    def test_invalid_paths(self):
        for path in ("","../x","/x","x/","a//b","a/../b","C:/x","a\\b","NUL","a/CON.txt","x."):
            with self.subTest(path=path):
                with self.assertRaisesRegex(VaultError,"invalid_name"):
                    self.v.relocate_file(self.ident,path)
        self.assertEqual(self.v.items[self.ident]["name"],"source.txt")

    def test_collisions_prefix_case_and_directory_alias(self):
        p = self.base/"other.txt"
        p.touch()
        other = self.v.import_file(p)
        self.v.relocate_file(other,"Docs/sub/other.txt")
        for path in ("DOCS","Docs/sub","Docs/sub/OTHER.txt","Docs/sub/other.txt/child","docs/different.txt"):
            with self.subTest(path=path):
                with self.assertRaisesRegex(VaultError,"duplicate_path"):
                    self.v.relocate_file(self.ident,path)
        self.assertTrue(self.v.relocate_file(self.ident,"Docs/sub/new.txt"))

    def test_repair_existing_duplicate(self):
        duplicate = self.v.import_file(self.src)
        self.v.relocate_file(duplicate,"different.txt")
        self.v.verify()
        target = self.v.export_tree(self.base)
        self.assertEqual((target/"source.txt").read_bytes(),(target/"different.txt").read_bytes())

    def test_failed_manifest_save_rolls_back_relocation(self):
        with patch.object(self.v,"_save",side_effect=Cancelled):
            with self.assertRaises(Cancelled):
                self.v.relocate_file(self.ident,"Documents/other.txt")
        self.v.close()
        self.v = ChunkVault.open(self.path,self.password)
        self.assertEqual(self.v.items[self.ident]["name"],"source.txt")
        self.v.verify()

    def add_folder(self):
        source = self.base/"Package"
        source.mkdir()
        (source/"one").write_bytes(b"one")
        (source/"two").write_bytes(b"two")
        return source,self.v.import_folder(source)

    def test_remove_folder_only_scope_and_reopen(self):
        source,ids = self.add_folder()
        self.assertEqual(self.v.folder_members(ids[0]),("Package",ids))
        self.assertEqual(self.v.remove_folder(ids[0]),2)
        self.v.close()
        self.v = ChunkVault.open(self.path,self.password)
        self.assertEqual(list(self.v.items),[self.ident])
        self.assertEqual((source/"one").read_bytes(),b"one")
        self.v.verify()

    def test_remove_folder_cancel_rolls_back(self):
        _,ids = self.add_folder()
        before = dict(self.v.items)
        with patch.object(self.v,"_save",side_effect=Cancelled):
            with self.assertRaises(Cancelled):
                self.v.remove_folder(ids[0])
        self.assertEqual(self.v.items,before)
        self.v.close()
        self.v = ChunkVault.open(self.path,self.password)
        self.assertEqual(self.v.items,before)
        self.v.verify()

    def test_remove_folder_root_file_rejected(self):
        with self.assertRaisesRegex(VaultError,"select_folder"):
            self.v.remove_folder(self.ident)
        self.assertIn(self.ident,self.v.items)

    def test_remove_folder_ambiguous_case_rejected(self):
        _, ids = self.add_folder()
        # Simulate old manifests made before case-collision checks.
        entry = self.v.items[ids[1]]
        altered = dict(self.v.items)
        altered[ids[1]] = {**entry,"folder":["PACKAGE"]}
        with self.v.db:
            self.v._save(altered)
        self.v.items = altered
        with self.assertRaisesRegex(VaultError,"duplicate_path"):
            self.v.remove_folder(ids[0])
        self.assertEqual(len(self.v.items),3)

    def test_ui_cancel_folder_removal_does_not_schedule(self):
        from app import App
        from unittest.mock import Mock
        _,ids = self.add_folder()
        app = App.__new__(App)
        app.vault = self.v
        app.lang = 0
        app.root = Mock()
        app.selected = Mock(return_value=ids[0])
        app.start_job = Mock()
        with patch("app.messagebox.askyesno",return_value=False) as confirm:
            app.remove_selected_folder()
        self.assertIn("Package",confirm.call_args.args[1])
        self.assertIn("2",confirm.call_args.args[1])
        app.start_job.assert_not_called()
        self.assertEqual(len(self.v.items),3)
