"""One engine per machine.

Two copies of vidgrab share one queue.json and one download folder. With
resume-on-launch that is not merely untidy: the second copy re-submits the same
unfinished jobs, so the same URL downloads twice into the same directory and the
two runs fight over the same .part files. Both then write the queue, and the
last writer wins.

So the engine takes an exclusive lock before it starts. The lock is held on an
open file descriptor, which means the operating system drops it when the process
exits however it exits — no stale lock to reason about after a crash.
"""

from __future__ import annotations

import json
import os
import sys

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl


class AlreadyRunning(Exception):
    """Raised when another vidgrab already holds the lock."""

    def __init__(self, url: str = "", pid: int = 0) -> None:
        super().__init__(f"vidgrab is already running at {url}" if url
                         else "vidgrab is already running")
        self.url = url
        self.pid = pid


class InstanceLock:
    def __init__(self, path: str) -> None:
        self.path = path
        self._fh = None

    def acquire(self) -> bool:
        """Take the lock, or return False if someone else holds it."""
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        # a+ so the file is created but an existing one is not truncated: the
        # holder's details must survive long enough for us to read them.
        fh = open(self.path, "a+")
        try:
            if sys.platform == "win32":
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return False
        self._fh = fh
        return True

    def write(self, **info) -> None:
        """Record how to reach this instance, for whoever tries to start next."""
        if not self._fh:
            return
        self._fh.seek(0)
        self._fh.truncate()
        json.dump({"pid": os.getpid(), **info}, self._fh)
        self._fh.flush()
        os.fsync(self._fh.fileno())

    def peek(self) -> dict:
        """Read the holder's details. Never raises; an unreadable lock is just
        an instance we cannot hand off to."""
        try:
            with open(self.path) as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def release(self) -> None:
        if not self._fh:
            return
        try:
            if sys.platform == "win32":
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            self._fh.close()
            self._fh = None
