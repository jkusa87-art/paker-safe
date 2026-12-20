"""Best-effort Windows session notifications; callback only records a lock request."""
import ctypes
import os

WM_WTSSESSION_CHANGE = 0x02B1
WM_POWERBROADCAST = 0x0218
WTS_LOCK_EVENTS = frozenset((2, 4, 6, 7))  # console/remote disconnect, logoff, lock
PBT_APMSUSPEND = 4


def requests_lock(message, wparam):
    return ((message == WM_WTSSESSION_CHANGE and wparam in WTS_LOCK_EVENTS)
            or (message == WM_POWERBROADCAST and wparam == PBT_APMSUSPEND))


class SessionGuard:
    """Attach to the Tk wrapper HWND in its own GUI thread; never touch Tk in callback."""
    def __init__(self):
        self.pending = False
        self.installed = False
        self._hooked = False
        self._hwnd = None
        self._callback = None

    def signal(self, message, wparam):
        if requests_lock(message, wparam):
            self.pending = True

    def consume(self):
        requested = self.pending
        self.pending = False
        return requested

    def install(self, child_hwnd):
        if os.name != "nt" or self._hooked:
            return False
        try:
            from ctypes import wintypes as w
            user = ctypes.WinDLL("user32", use_last_error=True)
            self._com = ctypes.WinDLL("comctl32", use_last_error=True)
            self._wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
            # Pointer-sized types are required for 64-bit Windows.
            callback_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT,
                                              ctypes.c_size_t, ctypes.c_ssize_t,
                                              ctypes.c_size_t, ctypes.c_size_t)
            user.GetAncestor.argtypes = [w.HWND, w.UINT]
            user.GetAncestor.restype = w.HWND
            self._hwnd = user.GetAncestor(child_hwnd, 2)  # GA_ROOT
            if not self._hwnd:
                return False
            self._com.SetWindowSubclass.argtypes = [w.HWND, callback_type, ctypes.c_size_t, ctypes.c_size_t]
            self._com.SetWindowSubclass.restype = w.BOOL
            self._com.RemoveWindowSubclass.argtypes = [w.HWND, callback_type, ctypes.c_size_t]
            self._com.RemoveWindowSubclass.restype = w.BOOL
            self._com.DefSubclassProc.argtypes = [w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
            self._com.DefSubclassProc.restype = ctypes.c_ssize_t
            self._wts.WTSRegisterSessionNotification.argtypes = [w.HWND, w.DWORD]
            self._wts.WTSRegisterSessionNotification.restype = w.BOOL
            self._wts.WTSUnRegisterSessionNotification.argtypes = [w.HWND]
            self._wts.WTSUnRegisterSessionNotification.restype = w.BOOL

            @callback_type
            def procedure(hwnd, msg, wp, lp, _ident, _data):
                self.signal(msg, wp)
                return self._com.DefSubclassProc(hwnd, msg, wp, lp)

            self._callback = procedure  # retain while native window uses it
            self._hooked = bool(self._com.SetWindowSubclass(self._hwnd, procedure, 1, 0))
            if not self._hooked:
                return False
            self.installed = bool(self._wts.WTSRegisterSessionNotification(self._hwnd, 0))
            if not self.installed:
                self.close()
            return self.installed
        except (OSError, AttributeError, ValueError):
            self.close()
            return False

    def close(self):
        if self.installed:
            self._wts.WTSUnRegisterSessionNotification(self._hwnd)
            self.installed = False
        if self._hooked:
            if self._com.RemoveWindowSubclass(self._hwnd, self._callback, 1):
                self._hooked = False
        # Keep the callback referenced even if native removal fails.
