"""Keeping the download engine current.

The .app bundles yt-dlp, which freezes the extractors at build time — and the
extractors are exactly the part that goes stale, because sites change every
week. A bundle built today stops working in a month and the user's only remedy
would be reinstalling the whole app.

So the bundled copy is a floor, not the last word. A newer yt-dlp is unpacked
into a writable directory that is put ahead of the bundle on sys.path, and
whichever copy is newer wins at import time.

There is no pip inside a frozen bundle, and there does not need to be: yt-dlp is
pure Python, so its wheel is a zip that can simply be unpacked. What matters is
that this downloads code and then runs it, so the wheel is checked against the
SHA-256 that PyPI publishes and is discarded on any mismatch.
"""

from __future__ import annotations

import json
import os
import hashlib
import re
import shutil
import ssl
import sys
import tempfile
import urllib.request
import zipfile

PYPI_URL = "https://pypi.org/pypi/yt-dlp/json"

# Refuse anything absurd for a ~3MB pure-Python wheel, so a redirect to
# something enormous cannot fill the disk.
MAX_WHEEL_BYTES = 40 << 20


def engine_dir() -> str:
    """Where an updated yt-dlp lives. Must be writable by the logged-in user."""
    if override := os.environ.get("VIDGRAB_ENGINE_DIR"):
        return os.path.expanduser(override)
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", "vidgrab", "engine")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
        return os.path.join(base, "vidgrab", "engine")
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return os.path.join(base, "vidgrab", "engine")


def ensure_on_path() -> None:
    """Put an updated yt-dlp ahead of the bundled one.

    Called from vidgrab/__init__.py, because it has to happen before anything
    does `import yt_dlp` — which core.py does at module scope.
    """
    d = engine_dir()
    if os.path.isdir(os.path.join(d, "yt_dlp")) and d not in sys.path:
        sys.path.insert(0, d)


def installed_version() -> str | None:
    """The version sitting in the engine dir, read without importing it.

    Importing would pin whichever copy loaded first for the life of the process,
    which is wrong when the point is to report what is about to be used.
    """
    path = os.path.join(engine_dir(), "yt_dlp", "version.py")
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return None
    m = re.search(r"^__version__\s*=\s*['\"]([^'\"]+)['\"]", text, re.M)
    return m.group(1) if m else None


def active_source() -> str:
    """Which copy of yt-dlp the running process actually imported."""
    try:
        import yt_dlp
    except ImportError:
        return "missing"
    loaded = os.path.realpath(os.path.dirname(os.path.dirname(yt_dlp.__file__ or "")))
    if loaded == os.path.realpath(engine_dir()):
        return "updated"
    if getattr(sys, "frozen", False):
        return "bundled"
    return "environment"


def latest_release(timeout: float = 20.0, url: str = PYPI_URL) -> tuple[str, str, str]:
    """Ask PyPI for the newest yt-dlp (or the release at `url`). Returns (version, wheel_url, sha256)."""
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        data = json.load(r)

    version = data["info"]["version"]
    for f in data["urls"]:
        # Pure Python, so there is exactly one wheel and it fits every platform.
        if f.get("packagetype") == "bdist_wheel" and f["filename"].endswith("-none-any.whl"):
            digest = (f.get("digests") or {}).get("sha256")
            if not digest:
                raise RuntimeError("PyPI did not publish a checksum for that release")
            return version, f["url"], digest
    raise RuntimeError(f"no portable wheel published for {data['info']['name']} {version}")


def _ejs_version(tree: str) -> str:
    """The yt-dlp-ejs release a yt-dlp tree was built against.

    YouTube's links only unscramble with the matching helper; yt-dlp refuses any
    other minor version and then finds no formats at all.
    """
    path = os.path.join(tree, "yt_dlp", "extractor", "youtube", "jsc", "_builtin", "vendor", "_info.py")
    try:
        with open(path, encoding="utf-8") as fh:
            m = re.search(r"^VERSION\s*=\s*['\"]([^'\"]+)['\"]", fh.read(), re.M)
    except OSError:
        return ""
    return m.group(1) if m else ""


def _download(url: str, sha256: str, timeout: float) -> bytes:
    if not url.startswith("https://"):
        raise RuntimeError("refusing to download the engine over plain HTTP")
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(url, timeout=timeout, context=ctx) as r:
        blob = r.read(MAX_WHEEL_BYTES + 1)
    if len(blob) > MAX_WHEEL_BYTES:
        raise RuntimeError("that download was far larger than a yt-dlp wheel")
    got = hashlib.sha256(blob).hexdigest()
    if got != sha256:
        # Never unpack something that does not match what PyPI vouched for.
        raise RuntimeError("the downloaded engine failed its checksum and was discarded")
    return blob


def _unpack(blob: bytes, into: str) -> None:
    with tempfile.NamedTemporaryFile(suffix=".whl", delete=False) as fh:
        fh.write(blob)
        wheel = fh.name
    try:
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                # A wheel should never contain absolute or escaping paths.
                if name.startswith("/") or ".." in name.split("/"):
                    raise RuntimeError("that wheel contained an unsafe path")
            z.extractall(into)
    finally:
        os.unlink(wheel)


def current_version() -> str:
    """Whatever version is importable right now."""
    try:
        import yt_dlp

        return yt_dlp.version.__version__
    except Exception:  # noqa: BLE001 - reporting must not raise
        return ""


def _parts(version: str) -> tuple:
    """Compare yt-dlp's date versions numerically.

    PyPI publishes 2026.7.4 while the package itself reports 2026.07.04 — the
    same release, spelled two ways. Comparing the strings would call every check
    an update and re-download the same wheel forever.
    """
    out: list = []
    for p in re.split(r"[.\-+_]", version.strip()):
        out.append((0, int(p)) if p.isdigit() else (1, p))
    return tuple(out)


def is_newer(candidate: str, current: str) -> bool:
    if not current:
        return True
    try:
        return _parts(candidate) > _parts(current)
    except TypeError:
        return candidate != current


def status() -> dict:
    """What the settings sheet needs to describe the engine."""
    return {
        "version": current_version(),
        "source": active_source(),
        "updated_version": installed_version(),
        "dir": engine_dir(),
    }


def update(timeout: float = 60.0) -> dict:
    """Fetch the newest yt-dlp and stage it for the next launch.

    The running process already imported yt-dlp and cannot swap it out
    underneath itself, so a successful update reports that a restart is needed
    rather than pretending it took effect.
    """
    running = current_version()
    version, url, digest = latest_release(timeout=timeout)

    if not is_newer(version, running):
        return {
            "updated": False,
            "version": running,
            "message": f"Already up to date — yt-dlp {running}.",
        }

    blob = _download(url, digest, timeout)

    dest = engine_dir()
    staging = dest + ".staging"
    previous = dest + ".previous"
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    _unpack(blob, staging)

    # Confirm the unpacked tree is what it claims before it replaces anything.
    staged = os.path.join(staging, "yt_dlp", "version.py")
    if not os.path.isfile(staged):
        shutil.rmtree(staging, ignore_errors=True)
        raise RuntimeError("the downloaded engine was missing yt_dlp; nothing was changed")

    # Stage the matching YouTube helper beside it, so it wins over an older one.
    if ejs := _ejs_version(staging):
        try:
            _, ejs_url, ejs_digest = latest_release(timeout, f"https://pypi.org/pypi/yt-dlp-ejs/{ejs}/json")
            _unpack(_download(ejs_url, ejs_digest, timeout), staging)
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    shutil.rmtree(previous, ignore_errors=True)
    if os.path.isdir(dest):
        os.rename(dest, previous)
    try:
        os.rename(staging, dest)
    except OSError:
        # Put back what was working before giving up.
        if os.path.isdir(previous):
            os.rename(previous, dest)
        shutil.rmtree(staging, ignore_errors=True)
        raise
    shutil.rmtree(previous, ignore_errors=True)

    return {
        "updated": True,
        "version": version,
        "previous": running,
        "message": f"Updated to {version}. Restart vidgrab to use it.",
    }
