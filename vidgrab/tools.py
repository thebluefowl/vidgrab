"""ffmpeg, ffprobe and deno for Macs that don't have them.

Without ffmpeg yt-dlp can't merge separate video and audio, so quality drops to
whatever single file a site offers; without a JS runtime YouTube hides most
formats. The release app doesn't bundle them (size, and a user's own copies are
better kept current), so it offers to fetch them once, into a folder of its own
that goes last on PATH.

Each download is pinned to one build and its publisher's SHA-256: this fetches
programs and then runs them, so anything else is refused.
"""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile

from . import engine_update

_FF = "https://ffmpeg.martin-riedl.de/download/macos/arm64/1795207104_9.1"
# name -> (zip url, sha256 of the zip, bytes, a program a user may have instead)
TOOLS: dict[str, tuple[str, str, int, tuple[str, ...]]] = {
    "ffmpeg": (f"{_FF}/ffmpeg.zip", "1f66e9a690a7f1c9e60b012379f8869c11818d1797f45b21dbb2f2564ba61ae1", 28623086, ()),
    "ffprobe": (f"{_FF}/ffprobe.zip", "6ef2df5f575042923a28537ab37adf936f28bf3e7b85de23a1447ed447ec1dbd", 28541295, ()),
    "deno": ("https://github.com/denoland/deno/releases/download/v2.9.9/deno-aarch64-apple-darwin.zip",
             "09a92f9c78ae8f6215631156dd5585f038aa81f9e20d185d6f8a7dcfe925e17f", 39730351, ("node", "bun")),
}

STATE = {"installing": False, "done": 0, "total": 0, "error": ""}
_LOCK = threading.Lock()


def tools_dir() -> str:
    return os.path.join(os.path.dirname(engine_update.engine_dir()), "bin")


def supported() -> bool:
    """The pinned builds are Apple Silicon macOS only."""
    return sys.platform == "darwin" and platform.machine() == "arm64"


def missing() -> list[str]:
    if not supported():
        return []
    return [n for n, (*_, alts) in TOOLS.items() if not any(shutil.which(p) for p in (n, *alts))]


def status() -> dict:
    with _LOCK:
        return {**STATE, "missing": missing(), "bytes": sum(TOOLS[n][2] for n in missing())}


def _fetch(url: str, sha256: str, size: int, into: str) -> None:
    """Stream `url` to the file `into`, refusing anything but the pinned bytes."""
    if not url.startswith("https://"):
        raise RuntimeError("refusing to download over plain HTTP")
    h = hashlib.sha256()
    got = 0
    req = urllib.request.Request(url, headers={"User-Agent": "vidgrab"})
    with urllib.request.urlopen(req, timeout=60, context=ssl.create_default_context()) as r, open(into, "wb") as fh:
        while chunk := r.read(1 << 20):
            got += len(chunk)
            if got > size + (1 << 20):
                raise RuntimeError(f"{os.path.basename(url)} was larger than expected")
            h.update(chunk)
            fh.write(chunk)
            with _LOCK:
                STATE["done"] += len(chunk)
    if h.hexdigest() != sha256:
        raise RuntimeError(f"{os.path.basename(url)} failed its checksum and was discarded")


def _install_one(name: str, dest_dir: str) -> None:
    url, sha256, size, _ = TOOLS[name]
    with tempfile.TemporaryDirectory(dir=dest_dir) as tmp:
        archive = os.path.join(tmp, "dl.zip")
        _fetch(url, sha256, size, archive)
        with zipfile.ZipFile(archive) as z:
            member = next((m for m in z.namelist() if os.path.basename(m) == name), None)
            if not member:
                raise RuntimeError(f"the {name} download did not contain {name}")
            z.extract(member, tmp)
        exe = os.path.join(tmp, member)
        os.chmod(exe, 0o755)
        # It must run here before it replaces anything (signature, architecture).
        subprocess.run([exe, "--version" if name == "deno" else "-version"],
                       capture_output=True, timeout=30, check=True)
        os.replace(exe, os.path.join(dest_dir, name))


def install() -> None:
    """Download whatever is missing. Runs on a background thread; progress in STATE."""
    with _LOCK:
        if STATE["installing"]:
            return
        names = missing()
        STATE.update(installing=True, done=0, total=sum(TOOLS[n][2] for n in names), error="")
    try:
        d = tools_dir()
        os.makedirs(d, exist_ok=True)
        for n in names:
            _install_one(n, d)
    except Exception as e:  # noqa: BLE001 - reported to the app, not raised into a thread
        with _LOCK:
            STATE["error"] = str(e) or type(e).__name__
    finally:
        with _LOCK:
            STATE["installing"] = False
