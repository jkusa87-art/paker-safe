import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, Mock
from operations import Task, checkpoint
from vault2 import ChunkVault, CHUNK
from app import App
import vault2

PASSWORD="a long test passphrase"

def finish(task):
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        result=task.poll()
        if result is not None:
            task.thread.join(1)
            return result
        time.sleep(.01)
    task.control.cancel()
    task.thread.join(2)
    raise AssertionError("task did not finish")

class JobTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir=Path(self.temp.name)
        self.path=self.dir/"x.psafe2"
        self.v=ChunkVault.create(self.path,PASSWORD)
        self.addCleanup(lambda:self.v.close() if self.v.key is not None else None)
        self.file=self.dir/"file"
        self.file.write_bytes(b"a" * (CHUNK+100))

    def pause(self,fn,method,call):
        entered=threading.Event()
        release=threading.Event()
        def paused(*args,**kw):
            value=fn(*args,**kw)
            entered.set()
            if not release.wait(5):
                raise RuntimeError("test timed out")
            return value
        with patch.object(vault2,method,side_effect=paused):
            task=Task(call)
            try:
                self.assertTrue(entered.wait(5))
                task.control.cancel()
            finally:
                release.set()
            return finish(task)

    def test_worker_access_and_progress(self):
        task=Task(lambda:self.v.import_file(self.file))
        status,ident=finish(task)
        self.assertEqual(status,"ok")
        self.assertIn(ident,self.v.items)
        self.v.verify()
        self.assertEqual(task.control.progress().phase,"publishing")

    def test_cancel_import_transaction(self):
        result=self.pause(vault2.seal,"seal",lambda:self.v.import_file(self.file))
        self.assertEqual(result,("cancelled",None))
        self.assertEqual(self.v.items,{})
        self.assertEqual(self.v.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],0)
        self.v.verify()

    def test_cancel_export_keeps_no_plaintext_target(self):
        ident=self.v.import_file(self.file)
        target=self.dir/"export"
        result=self.pause(vault2.unseal,"unseal",lambda:self.v.export_file(ident,target))
        self.assertEqual(result,("cancelled",None))
        self.assertFalse(target.exists())
        self.assertEqual(list(self.dir.glob(".paker-export-*")),[])
        self.v.verify()

    def test_cancel_password_rotation_rolls_back(self):
        self.v.import_file(self.file)
        salt,key=self.v.salt,self.v.key
        result=self.pause(vault2.seal,"seal",lambda:self.v.change_password(PASSWORD,"new secret passphrase"))
        self.assertEqual(result,("cancelled",None))
        self.assertEqual((self.v.salt,self.v.key),(salt,key))
        self.v.verify()
        self.v.close()
        self.v=ChunkVault.open(self.path,PASSWORD)
        self.v.verify()

    def test_cancel_after_published_reports_actual_success(self):
        entered=threading.Event()
        release=threading.Event()
        def job():
            ident=self.v.import_file(self.file)
            entered.set()
            release.wait(5)
            return ident
        task=Task(job)
        try:
            self.assertTrue(entered.wait(5))
            task.control.cancel()
        finally:
            release.set()
        status,ident=finish(task)
        self.assertEqual(status,"ok")
        self.assertIn(ident,self.v.items)

    def test_progress_phase_reset_and_cancel(self):
        def fn():
            checkpoint("reading",10)
            checkpoint("reading",20)
            checkpoint("writing",3)
            return True
        task=Task(fn)
        self.assertEqual(finish(task),("ok",True))
        self.assertEqual(task.control.progress().phase,"writing")
        self.assertEqual(task.control.progress().bytes_done,3)

    def test_cancel_backup_no_destination(self):
        self.v.import_file(self.file)
        entered=threading.Event(); release=threading.Event()
        orig=self.v.verify
        def verify():
            orig()
            entered.set()
            release.wait(5)
        target=self.dir/"backup.psafe2"
        with patch.object(self.v,"verify",side_effect=verify):
            task=Task(lambda:self.v.backup(target))
            try:
                self.assertTrue(entered.wait(5))
                task.control.cancel()
            finally:
                release.set()
            self.assertEqual(finish(task),("cancelled",None))
        self.assertFalse(target.exists())
        self.assertFalse(list(self.dir.glob(".paker-backup-*")))

    def test_ui_lock_deferred_while_worker_owns_vault(self):
        app=App.__new__(App)
        app.job=Mock()
        app.vault=Mock()
        app.drive=Mock()
        app.lock_after_job=False
        app.cancel_job=Mock()
        app.lock()
        self.assertTrue(app.lock_after_job)
        app.cancel_job.assert_called_once()
        app.vault.close.assert_not_called()
        app.drive.close.assert_not_called()

    def test_ui_lock_completes_only_after_worker_result(self):
        app=App.__new__(App)
        app.job=Mock()
        app.job.poll.return_value=("cancelled",None)
        app.job_done=Mock()
        done=app.job_done
        app.lock_after_job=True
        app.exit_after_job=False
        app.lock=Mock()
        app.info=Mock()
        app.poll_job()
        self.assertIsNone(app.job)
        app.lock.assert_called_once()
        app.info.assert_called_once_with("cancelled")
        done.assert_not_called()

if __name__=="__main__":
    unittest.main()
