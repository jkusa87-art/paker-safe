"""Cooperative operation cancellation and thread-safe progress, no UI dependencies."""
from contextvars import ContextVar
from dataclasses import dataclass
import queue
import threading

_active = ContextVar("paker_operation", default=None)


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Progress:
    phase: str
    bytes_done: int


class Control:
    def __init__(self):
        self._cancel = threading.Event()
        self._lock = threading.Lock()
        self._progress = Progress("working", 0)

    def cancel(self):
        self._cancel.set()

    @property
    def cancelled(self):
        return self._cancel.is_set()

    def progress(self):
        with self._lock:
            return self._progress

    def checkpoint(self, phase=None, advance=0):
        if self.cancelled:
            raise Cancelled("cancelled")
        if phase is not None:
            with self._lock:
                last=self._progress
                self._progress=Progress(phase, (last.bytes_done if last.phase==phase else 0)+advance)


def checkpoint(phase=None, advance=0):
    control=_active.get()
    if control:
        control.checkpoint(phase,advance)


class Task:
    """One serialized worker; caller must not access shared vault until result."""
    def __init__(self, func):
        self.control=Control()
        self.results=queue.Queue(maxsize=1)
        def run():
            token=_active.set(self.control)
            try:
                checkpoint()
                value=func()
                result=("ok",value)
            except Cancelled:
                result=("cancelled",None)
            except BaseException as e:
                # A public key, not traceback or arbitrary exception detail.
                result=("error",str(e) if type(e).__name__ in {"VaultError","DriveError"} else "generic")
            finally:
                _active.reset(token)
            self.results.put(result)
        self.thread=threading.Thread(target=run,daemon=False)
        self.thread.start()

    def poll(self):
        try:
            return self.results.get_nowait()
        except queue.Empty:
            return None
