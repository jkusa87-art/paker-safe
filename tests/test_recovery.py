from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from vault import VaultError
from vault2 import ChunkVault
from recovery import create_kit,recover_copy,encode_code,decode_code,LENGTH
from operations import Task

PASSWORD="a long test passphrase"
NEW="a different strong passphrase"

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir=Path(self.temp.name)
        self.source=self.dir/"original.psafe2"
        self.target=self.dir/"recovered.psafe2"
        self.kit=self.dir/"offline.psafek"
        self.v=ChunkVault.create(self.source,PASSWORD)
        self.addCleanup(lambda:self.v.close() if self.v.key is not None else None)
        p=self.dir/"secret.txt"
        self.content=b"private-marker"*100000
        p.write_bytes(self.content)
        self.ident=self.v.import_file(p)

    def test_code_roundtrip_and_validation(self):
        secret=bytes(range(32))
        code=encode_code(secret)
        self.assertEqual(len(code.replace("-","")),52)
        self.assertEqual(decode_code(code.lower()),secret)
        self.assertEqual(decode_code(code.replace("-"," ")),secret)
        for invalid in ("", "A"*51, "0"*52, "A"*51+"B", "A"*129):
            with self.assertRaisesRegex(VaultError,"recovery_code"):
                decode_code(invalid)

    def test_kit_and_recovery_original_preserved(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        raw=self.kit.read_bytes()
        self.assertEqual(len(raw),LENGTH)
        self.assertNotIn(self.v.key,raw)
        self.assertNotIn(code.encode(),raw)
        self.assertNotIn(b"secret.txt",raw)
        self.v.close()
        original=self.source.read_bytes()
        recover_copy(self.source,self.kit,code,self.target,NEW)
        self.assertEqual(self.source.read_bytes(),original)
        with self.assertRaisesRegex(VaultError,"authentication"):
            ChunkVault.open(self.target,PASSWORD)
        new=ChunkVault.open(self.target,NEW)
        try:
            new.verify()
            new.export_file(self.ident,self.dir/"out")
            self.assertEqual((self.dir/"out").read_bytes(),self.content)
        finally:
            new.close()
        self.assertNotIn(b"private-marker",self.target.read_bytes())
        with self.assertRaisesRegex(VaultError,"recovery_mismatch"):
            recover_copy(self.target,self.kit,code,self.dir/"other.psafe2","another long password")

    def test_wrong_password_no_kit(self):
        with self.assertRaisesRegex(VaultError,"authentication"):
            create_kit(self.v,NEW,self.kit)
        self.assertFalse(self.kit.exists())

    def test_kit_no_overwrite(self):
        self.kit.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            create_kit(self.v,PASSWORD,self.kit)
        self.assertEqual(self.kit.read_bytes(),b"existing")

    def test_wrong_code_and_tampering(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        self.v.close()
        wrong=encode_code(bytes(32))
        with self.assertRaisesRegex(VaultError,"authentication"):
            recover_copy(self.source,self.kit,wrong,self.target,NEW)
        raw=self.kit.read_bytes()
        self.kit.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaisesRegex(VaultError,"authentication"):
            recover_copy(self.source,self.kit,code,self.target,NEW)
        self.assertFalse(self.target.exists())

    def test_old_kit_matches_backup_not_rotated_vault(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        backup=self.dir/"before.psafe2"
        self.v.backup(backup)
        self.v.change_password(PASSWORD,NEW)
        self.v.close()
        with self.assertRaisesRegex(VaultError,"recovery_mismatch"):
            recover_copy(self.source,self.kit,code,self.target,"another passphrase long")
        self.assertFalse(self.target.exists())
        recover_copy(backup,self.kit,code,self.target,"another passphrase long")
        restored=ChunkVault.open(self.target,"another passphrase long")
        try:
            restored.verify()
        finally:
            restored.close()

    def test_different_vault_rejected(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        p=self.dir/"unrelated.psafe2"
        other=ChunkVault.create(p,PASSWORD)
        other.close()
        with self.assertRaisesRegex(VaultError,"recovery_mismatch"):
            recover_copy(p,self.kit,code,self.target,NEW)

    def test_corrupted_source_refuses_kit_and_recovery(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        with self.v.db:
            self.v.db.execute("DELETE FROM chunks WHERE fid=?",(self.ident,))
        with self.assertRaisesRegex(VaultError,"authentication"):
            create_kit(self.v,PASSWORD,self.dir/"bad.psafek")
        self.v.close()
        with self.assertRaisesRegex(VaultError,"authentication"):
            recover_copy(self.source,self.kit,code,self.target,NEW)
        self.assertFalse(self.target.exists())

    def test_recovery_no_overwrite_and_short_passphrase(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        self.v.close()
        with self.assertRaisesRegex(VaultError,"password_length"):
            recover_copy(self.source,self.kit,code,self.target,"short")
        self.target.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            recover_copy(self.source,self.kit,code,self.target,NEW)
        self.assertEqual(self.target.read_bytes(),b"existing")

    def test_cancel_recovery_before_rekey(self):
        code=create_kit(self.v,PASSWORD,self.kit)
        self.v.close()
        original=self.source.read_bytes()
        entered=threading.Event()
        release=threading.Event()
        original_rotate=ChunkVault._rotate_key
        def pause(v,new):
            entered.set()
            release.wait(5)
            return original_rotate(v,new)
        with patch.object(ChunkVault,"_rotate_key",pause):
            task=Task(lambda:recover_copy(self.source,self.kit,code,self.target,NEW))
            try:
                self.assertTrue(entered.wait(5))
                task.control.cancel()
            finally:
                release.set()
            task.thread.join(10)
            self.assertEqual(task.poll(),("cancelled",None))
        self.assertFalse(self.target.exists())
        self.assertEqual(self.source.read_bytes(),original)
        self.assertEqual(list(self.dir.glob(".paker-recover-*")),[])

if __name__=="__main__":
    unittest.main()
