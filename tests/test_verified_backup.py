"""Defensive verification of the on-disk staged PSafe2 backup."""
from pathlib import Path
import tempfile
import sqlite3
from contextlib import closing
import unittest
from unittest.mock import patch

from operations import Cancelled
from vault import VaultError
from vault2 import ChunkVault, seal, chunk_aad

PASSWORD = "a long experimental passphrase"


class VerifiedBackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.v = ChunkVault.create(self.dir / "source.psafe2", PASSWORD)
        self.addCleanup(self.v.close)
        source = self.dir / "data.txt"
        source.write_bytes(b"secret")
        self.ident = self.v.import_file(source)
        self.target = self.dir / "backup.psafe2"

    def assert_clean(self):
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.dir.glob(".paker-backup-*")))
        self.v.verify()

    def alter_copy(self, modify):
        original = self.v._copy_database
        def copy(path):
            original(path)
            with closing(sqlite3.connect(path)) as db, db:
                modify(db)
        with patch.object(self.v, "_copy_database", side_effect=copy):
            with self.assertRaises(VaultError):
                self.v.backup(self.target)
        self.assert_clean()

    def test_roundtrip_exact_rows_and_no_stage(self):
        self.v.backup(self.target)
        candidate = ChunkVault.open(self.target, PASSWORD)
        try:
            self.assertEqual(candidate.items, self.v.items)
            candidate.verify()
            self.assertEqual(candidate.db.execute("SELECT blob FROM chunks").fetchall(),
                             self.v.db.execute("SELECT blob FROM chunks").fetchall())
        finally:
            candidate.close()
        self.assertFalse(list(self.dir.glob(".paker-backup-*")))

    def test_corrupted_copy_rejected(self):
        self.alter_copy(lambda db: db.execute("UPDATE chunks SET blob=zeroblob(length(blob))"))

    def test_valid_but_different_chunk_rejected(self):
        replacement = seal(self.v.key, b"change", chunk_aad(self.v.vid, self.ident, 0))
        self.alter_copy(lambda db: db.execute("UPDATE chunks SET blob=?", (replacement,)))

    def test_authenticated_changed_manifest_rejected(self):
        entries = {self.ident: dict(self.v.items[self.ident], name="renamed.txt")}
        blob = self.v._encode(entries)
        self.alter_copy(lambda db: db.execute("UPDATE meta SET blob=?", (blob,)))

    def test_other_identity_rejected(self):
        self.alter_copy(lambda db: db.execute("UPDATE meta SET vid=randomblob(16)"))

    def test_cancel_during_verification_cleans_stage(self):
        with patch.object(self.v, "_verify_backup", side_effect=Cancelled):
            with self.assertRaises(Cancelled):
                self.v.backup(self.target)
        self.assert_clean()

    def test_destination_created_during_validation_not_overwritten(self):
        original = self.v._verify_backup
        def validate(path):
            original(path)
            self.target.write_bytes(b"existing")
        with patch.object(self.v, "_verify_backup", side_effect=validate):
            with self.assertRaises(FileExistsError):
                self.v.backup(self.target)
        self.assertEqual(self.target.read_bytes(), b"existing")
        self.assertFalse(list(self.dir.glob(".paker-backup-*")))
        self.v.verify()
