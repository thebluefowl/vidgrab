"""Clipboard watching: copy a URL anywhere, it lands in the queue."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import threading
import time

URL_RE = re.compile(r"https?://[^\s<>\"']{6,2000}")

# Pages that are never a video on their own — copying one of these should not
# kick off a download.
IGNORE = re.compile(r"^https?://(127\.0\.0\.1|localhost)[:/]")


def _reader() -> list[str] | None:
    if sys.platform == "darwin":
        return ["pbpaste"]
    if sys.platform == "win32":
        return ["powershell", "-NoProfile", "-Command", "Get-Clipboard"]
    for cmd in (["wl-paste", "--no-newline"], ["xclip", "-selection", "clipboard", "-o"],
                ["xsel", "--clipboard", "--output"]):
        if shutil.which(cmd[0]):
            return cmd
    return None


def available() -> bool:
    return _reader() is not None


def read() -> str:
    cmd = _reader()
    if not cmd:
        return ""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
        return r.stdout or ""
    except Exception:  # noqa: BLE001
        return ""


def find_url(text: str) -> str:
    for m in URL_RE.finditer(text.strip()):
        url = m.group(0).rstrip(").,;'\"")
        if not IGNORE.match(url):
            return url
    return ""


class Watcher:
    """Polls the clipboard and hands each new URL to `on_url` exactly once."""

    def __init__(self, on_url, interval: float = 1.0) -> None:
        self.on_url = on_url
        self.interval = interval
        self.seen: set[str] = set()
        self.enabled = False
        self.last: str = ""
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start(self) -> None:
        # Whatever is on the clipboard when watching starts is pre-existing, not
        # a fresh copy — remember it so it does not download immediately.
        current = find_url(read())
        if current:
            self.seen.add(current)
        self.enabled = True
        self._stop.clear()
        if not self._thread or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self.enabled = False
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            if self.enabled:
                url = find_url(read())
                if url and url not in self.seen:
                    self.seen.add(url)
                    self.last = url
                    try:
                        self.on_url(url)
                    except Exception:  # noqa: BLE001
                        pass
            time.sleep(self.interval)
