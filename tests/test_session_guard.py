"""Session privacy logic; native messages are synthetic, not a real OS lock."""
import os
import time
import unittest
from unittest.mock import Mock

from app import App
from session_guard import SessionGuard, WM_WTSSESSION_CHANGE, WM_POWERBROADCAST


class GuardTests(unittest.TestCase):
    def make_app(self):
        app = App.__new__(App)
        app.vault = Mock()
        app.drive = None
        app.job = None
        app.last = time.monotonic()
        app.root = Mock()
        app.root.state.return_value = "normal"
        app.session_guard = SessionGuard()
        app.lock = Mock()
        return app

    def test_disconnect_lock_logoff_and_suspend_latch(self):
        for msg, param in [(WM_WTSSESSION_CHANGE, x) for x in (2,4,6,7)] + [(WM_POWERBROADCAST,4)]:
            guard = SessionGuard()
            guard.signal(msg,param)
            guard.signal(WM_WTSSESSION_CHANGE,8)  # unlock must not clear request
            self.assertTrue(guard.consume())
            self.assertFalse(guard.consume())

    def test_unrelated_messages_do_not_lock(self):
        guard = SessionGuard()
        for param in (1,3,5,8,9,15):
            guard.signal(WM_WTSSESSION_CHANGE,param)
        guard.signal(0,7)
        self.assertFalse(guard.consume())

    def test_session_event_locks_active_vault(self):
        app = self.make_app()
        app.session_guard.signal(WM_WTSSESSION_CHANGE,7)
        app.tick()
        app.lock.assert_called_once()
        app.root.after.assert_called_once()

    def test_minimized_locks_without_windows_registration(self):
        app = self.make_app()
        app.root.state.return_value = "iconic"
        app.tick()
        app.lock.assert_called_once()

    def test_normal_window_does_not_lock(self):
        app = self.make_app()
        app.tick()
        app.lock.assert_not_called()

    def test_pending_oauth_counts_as_sensitive_until_invalidated(self):
        app = self.make_app()
        app.vault = None
        app.drive_pending = True
        app.drive_invalidated = False
        app.session_guard.signal(WM_WTSSESSION_CHANGE,7)
        app.tick()
        app.lock.assert_called_once()
        app.drive_invalidated = True
        self.assertFalse(app.has_private_session())

    def test_lock_invalidates_oauth_while_worker_owns_vault(self):
        app = self.make_app()
        app.job = Mock()
        app.drive_pending = True
        app.drive_invalidated = False
        app.drive_generation = 3
        app.lock_after_job = False
        app.cancel_job = Mock()
        App.lock(app)
        self.assertEqual(app.drive_generation,4)
        self.assertTrue(app.drive_invalidated)
        self.assertTrue(app.lock_after_job)
        app.vault.close.assert_not_called()
        App.lock(app)
        self.assertEqual(app.drive_generation,4)

    @unittest.skipUnless(os.name == "nt", "Windows native HWND test")
    def test_native_callback_receives_synthetic_message(self):
        import ctypes
        from ctypes import wintypes as w
        import tkinter as tk
        root = tk.Tk()
        root.update_idletasks()
        guard = SessionGuard()
        try:
            if not guard.install(root.winfo_id()):
                self.skipTest("WTS registration unavailable in this runner")
            user = ctypes.WinDLL("user32")
            user.SendMessageW.argtypes = [w.HWND,w.UINT,ctypes.c_size_t,ctypes.c_ssize_t]
            user.SendMessageW.restype = ctypes.c_ssize_t
            user.SendMessageW(guard._hwnd,WM_WTSSESSION_CHANGE,7,0)
            self.assertTrue(guard.consume())
        finally:
            guard.close()
            root.destroy()
