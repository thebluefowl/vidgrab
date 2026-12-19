"""Local web UI. Stdlib HTTP server, no framework, binds to 127.0.0.1 only."""

from __future__ import annotations

import dataclasses
import functools
import json
import mimetypes
import hmac
import os
import secrets
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import clipboard, core, notify, settings as prefs, singleton, state

# Held for the life of the process; the OS releases it if we die badly.
LOCK = singleton.InstanceLock(os.path.join(state.STATE_DIR, "instance.lock"))

# Set by desktop.py so a second launch can raise the window that already exists
# rather than opening a rival one.
FOCUS_HOOK = None


def _web_dir() -> str:
    # PyInstaller unpacks bundled data into a temporary tree and points
    # sys._MEIPASS at it; outside a bundle the pages sit next to the package.
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "web")
    # Inside the package, so `pipx install .` ships the UI along with the code.
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


WEB_DIR = _web_dir()

NOTIFY = True  # toggled from the UI, persisted in settings.json

# The app-level preferences, as last saved. Loaded properly in start().
SETTINGS: dict[str, object] = dict(prefs.DEFAULTS)


def _on_finish(job: core.Job) -> None:
    if not NOTIFY:
        return
    if job.status == "done":
        notify.send("Download finished", job.title, sound="Glass")
    elif job.status == "error":
        notify.send("Download failed", f"{job.title}: {job.error}", sound="Basso")


MANAGER = core.Manager(workers=3, on_change=state.save, on_finish=_on_finish)

# Options used for clipboard-triggered downloads; the UI keeps these in sync with
# its own form so a copied URL behaves like one you pasted.
WATCH_OPTS: dict[str, object] = {}


def _queue_from_clipboard(url: str) -> None:
    o = _options_from(dict(WATCH_OPTS))
    MANAGER.submit(url, o)
    notify.send("Queued from clipboard", url)


WATCHER = clipboard.Watcher(_queue_from_clipboard)


def _coerce(field: str, current, value):
    if isinstance(current, bool):
        return bool(value)
    if isinstance(current, int):
        if isinstance(value, str):
            # The UI sends durations as clock time ("5:00") and sizes as "10M".
            if field == "live_duration":
                return int(core.parse_timestamp(value))
            return _parse_size(value)
        return int(value)
    return value


def _parse_size(s: str) -> int:
    s = s.strip().upper()
    if not s:
        return 0
    mult = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}.get(s[-1])
    return int(float(s[:-1]) * mult) if mult else int(float(s))


def _options_from(payload: dict) -> core.Options:
    o = core.Options()
    for k, v in payload.items():
        if k in ("url", "urls"):
            continue
        if hasattr(o, k) and v is not None and v != "":
            try:
                setattr(o, k, _coerce(k, getattr(o, k), v))
            except (TypeError, ValueError) as e:
                raise ValueError(f"bad value for {k}: {v!r} ({e})") from e
    # An empty folder means "wherever the settings say", not the built-in default.
    o.out_dir = os.path.expanduser(o.out_dir) if o.out_dir else prefs.out_dir(SETTINGS)
    # Both of these fail here, once and legibly, rather than once per job in the
    # middle of a download where the only symptom is a red card.
    _check_writable(o.out_dir)
    if o.section:
        core.parse_section(o.section)
    return o


def _settings_view() -> dict:
    """Settings plus the derived values the UI would otherwise have to guess."""
    return {
        **SETTINGS,
        "resolved_out_dir": prefs.out_dir(SETTINGS),
        "clipboard": clipboard.available(),
        "browsers": installed_browsers(),
    }


def _apply_settings(values: dict, persist: bool = False) -> dict:
    """Validate, put into effect, and optionally write to disk.

    Everything here takes effect on the running app, so a change made in the
    settings sheet does not need a restart to matter.
    """
    global SETTINGS, NOTIFY
    # An unusable value falls back to what is already in force, not to the
    # built-in default: a typo should not quietly reset an unrelated preference.
    clean = prefs.clean(values, base=SETTINGS)

    # Validate before anything is written or applied, so a rejected folder does
    # not end up on disk to be loaded again at the next launch.
    if clean["out_dir"]:
        _check_writable(os.path.expanduser(clean["out_dir"]))

    if persist:
        prefs.save(clean)

    SETTINGS = clean
    NOTIFY = bool(clean["notify"])
    MANAGER.set_workers(int(clean["workers"]))

    if clean["watch_clipboard"] and clipboard.available():
        WATCHER.start()
    elif not clean["watch_clipboard"]:
        WATCHER.stop()

    return _settings_view()


def _cookie_dir() -> str:
    return os.path.join(state.STATE_DIR, "cookies")


def _netscape(cookies: list) -> str:
    """Render browser cookies as a Netscape cookies.txt that yt-dlp can load."""
    if len(cookies) > 5000:
        raise ValueError("too many cookies")
    clean = lambda v: str(v).replace("\t", " ").replace("\r", "").replace("\n", "")  # noqa: E731
    lines = ["# Netscape HTTP Cookie File"]
    for c in cookies:
        if not isinstance(c, dict) or not c.get("domain") or not c.get("name"):
            raise ValueError("each cookie needs a domain and a name")
        domain = clean(c["domain"])
        exp = c.get("expires") or c.get("expirationDate")
        # Session cookies get a day: an expiry of 0 reads as already expired.
        exp = int(exp) if exp else int(time.time()) + 86400
        lines.append("\t".join([
            ("#HttpOnly_" if c.get("httpOnly") else "") + domain,
            "FALSE" if c.get("hostOnly") else "TRUE",
            clean(c.get("path") or "/"),
            "TRUE" if c.get("secure") else "FALSE",
            str(exp), clean(c["name"]), clean(c.get("value", "")),
        ]))
    return "\n".join(lines) + "\n"


def _write_cookies(cookies: list) -> str:
    text = _netscape(cookies)
    d = _cookie_dir()
    os.makedirs(d, mode=0o700, exist_ok=True)
    path = os.path.join(d, uuid.uuid4().hex + ".txt")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(text)
    return path


def _sweep_cookies() -> None:
    """Delete cookie files no job in the list refers to (removed, cleared, orphaned)."""
    d = _cookie_dir()
    if not os.path.isdir(d):
        return
    used = {os.path.abspath(j.opts.cookie_file) for j in list(MANAGER.jobs.values()) if j.opts.cookie_file}
    for name in os.listdir(d):
        full = os.path.abspath(os.path.join(d, name))
        if full not in used:
            try:
                os.unlink(full)
            except OSError:
                pass


# One-time secrets, in memory only: code -> expiry, ticket -> (job id, expiry).
PAIR_TTL, TICKET_TTL = 120, 600
PAIRS: dict[str, float] = {}
EXT_SEEN = {"at": 0.0}  # last time the extension proved it holds the token
TICKETS: dict[str, tuple[str, float]] = {}
_SECRETS_LOCK = threading.Lock()

PAIR_PAGE = (b"<!doctype html><meta charset=utf-8><title>vidgrab</title>"
             b"<body style='font:16px system-ui;padding:3em'><p id=s>Connecting vidgrab\xe2\x80\xa6 "
             b"you can close this tab once it says Connected.</p>")


def _new_secret(table: dict, value, ttl: int) -> str:
    key = secrets.token_urlsafe(16)
    now = time.time()
    with _SECRETS_LOCK:
        for k in [k for k, v in table.items() if (v if isinstance(v, float) else v[1]) < now]:
            del table[k]
        table[key] = value
    return key


def _take(table: dict, presented: str):
    """Pop the entry matching `presented` (constant-time compare) if unexpired, else None."""
    now = time.time()
    with _SECRETS_LOCK:
        hit = None
        for k in list(table):
            if hmac.compare_digest(k.encode(), presented.encode()):
                hit = k
        if hit is None:
            return None
        v = table.pop(hit)
    return v if (v if isinstance(v, float) else v[1]) >= now else None


def _enqueue(body: dict) -> dict:
    url = str(body.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("url must be http(s)")
    cookies = body.get("cookies") or []
    if not isinstance(cookies, list):
        raise ValueError("cookies must be a list")
    o = _options_from(dict(WATCH_OPTS))
    o.referer = str(body.get("referer") or body.get("page_url") or "")
    o.user_agent = str(body.get("user_agent") or "")
    path = ""
    if cookies:
        path = _write_cookies(cookies)
        o.cookie_file, o.cookies_from_browser = path, ""
    try:
        job = MANAGER.submit(url, o)
    except Exception:
        if path:
            os.unlink(path)
        raise
    if body.get("title"):
        job.title = str(body["title"])[:300]
    # A valid capture ticket means this job is the retry of a failed one.
    hit = _take(TICKETS, str(body.get("capture") or ""))
    old = MANAGER.get(hit[0]) if hit else None
    if old and old.status in ("error", "cancelled"):
        job.tries = old.tries + 1
        job.replaces = old.id
        if not job.title:
            job.title = old.title
        MANAGER.remove(old.id)
        _sweep_cookies()
    return {"id": job.id}


def _check_writable(path: str) -> None:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as e:
        raise ValueError(f"can't use that folder: {path} ({e.strerror or e})") from e
    if not os.path.isdir(path):
        raise ValueError(f"not a folder: {path}")
    if not os.access(path, os.W_OK):
        raise ValueError(f"no permission to write to {path}")


class Handler(BaseHTTPRequestHandler):
    server_version = "vidgrab"

    # -- plumbing
    def log_message(self, fmt, *args):  # quieter console
        if os.environ.get("VIDGRAB_VERBOSE"):
            super().log_message(fmt, *args)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return {}

    def _own_origins(self) -> set[str]:
        port = self.server.server_address[1]
        return {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    def _deny(self, why: str) -> bool:
        self._json({"error": why}, 403)
        return False

    def _guard(self, path: str, post: bool) -> bool:
        """False (after replying 403) unless the caller is one we trust.

        Host blocks DNS rebinding; Origin blocks other websites driving the API.
        No Origin means curl, the CLI or pywebview, as before.
        """
        if self.headers.get("Host", "") not in {o[7:] for o in self._own_origins()}:
            return self._deny("bad Host header")
        origin = self.headers.get("Origin")
        if origin is None or origin in self._own_origins():
            return True
        # Extensions may only enqueue (with the pairing token) or claim a pairing
        # code (which is itself the proof). The token endpoint never answers a foreign Origin.
        if post and origin.startswith("chrome-extension://") and (
                path == "/api/pair-claim" or (path == "/api/enqueue" and self._token_ok())):
            return True
        return self._deny("foreign origin not allowed")

    def _token_ok(self) -> bool:
        got = self.headers.get("X-Vidgrab-Token", "")
        ok = bool(got) and hmac.compare_digest(got.encode(), state.extension_token().encode())
        if ok:
            EXT_SEEN["at"] = time.time()
        return ok

    # -- routes
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if not self._guard(path, post=False):
            return
        try:
            if path == "/api/extension-token":
                if self.headers.get("Origin") is not None and self.headers["Origin"] not in self._own_origins():
                    return self._deny("foreign origin not allowed")
                ext = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extension")
                return self._json({"token": state.extension_token(), "seen": EXT_SEEN["at"],
                                   "extension_dir": ext if os.path.isdir(ext) else ""})
            if path == "/pair":
                return self._send(200, PAIR_PAGE, "text/html; charset=utf-8")
            if not path.startswith("/api/"):
                return self._static(path)
            if path == "/api/jobs":
                return self._json({"jobs": MANAGER.list()})
            if path == "/api/engine":
                info = core.engine_info()
                info["clipboard"] = clipboard.available()
                info["watching"] = WATCHER.enabled
                info["notify"] = NOTIFY
                from . import engine_update

                info["settings"] = _settings_view()
                info["engine"] = engine_update.status()
                return self._json(info)
            if path == "/api/settings":
                return self._json(_settings_view())
            if path == "/api/leftovers":
                found = core.leftovers(prefs.out_dir(SETTINGS))
                return self._json({"count": len(found), "bytes": sum(b for _, b in found)})
        except Exception as e:  # noqa: BLE001 - a JSON error beats a dead socket
            return self._json({"error": core._clean(str(e)) or type(e).__name__}, 500)
        self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if not self._guard(path, post=True):
            return
        body = self._body()
        try:
            if path == "/api/enqueue":
                if not self._token_ok():
                    return self._deny("missing or wrong X-Vidgrab-Token")
                return self._json(_enqueue(body))
            if path == "/api/pair-start":
                code = _new_secret(PAIRS, time.time() + PAIR_TTL, PAIR_TTL)
                port = self.server.server_address[1]
                url = f"http://127.0.0.1:{port}/pair?code={code}"
                return self._json({"code": code, "url": url, "browser": _open_page(url, str(body.get("browser", "")))})
            if path == "/api/pair-claim":
                if not str(self.headers.get("Origin", "")).startswith("chrome-extension://"):
                    return self._deny("only the extension can claim a code")
                if _take(PAIRS, str(body.get("code") or "")) is None:
                    print("extension pairing refused: bad or expired code", flush=True)
                    return self._deny("bad or expired code")
                EXT_SEEN["at"] = time.time()
                print("extension paired", flush=True)
                return self._json({"token": state.extension_token()})
            if path == "/api/probe":
                url = (body.get("url") or "").strip()
                if not url:
                    return self._json({"error": "url required"}, 400)
                return self._json(core.probe(url, _options_from(body)))
            if path == "/api/download":
                urls = body.get("urls") or ([body["url"]] if body.get("url") else [])
                urls = [u.strip() for u in urls if u and u.strip()]
                if not urls:
                    return self._json({"error": "url required"}, 400)
                o = _options_from(body)
                ids = [MANAGER.submit(u, o).id for u in urls]
                return self._json({"ids": ids})
            if path == "/api/cancel":
                return self._json({"ok": MANAGER.cancel(body.get("id", ""))})
            if path == "/api/open-page":
                # Hand a failed video's page to the user's own browser, so they can
                # get past a bot check or sign in there; vidgrab then uses its cookies.
                job = MANAGER.get(body.get("id", ""))
                if not job:
                    return self._json({"error": "no such job"}, 404)
                if not job.url.startswith(("http://", "https://")):
                    return self._json({"error": "that is not a web page"}, 400)
                ticket = _new_secret(TICKETS, (job.id, time.time() + TICKET_TTL), TICKET_TTL)
                base, _, frag = job.url.partition("#")
                # The extension strips this fragment before the site sees it.
                used = _open_page(f"{base}#{frag + '&' if frag else ''}vidgrab-capture={ticket}", str(body.get("browser", "")))
                return self._json({"ok": True, "browser": used, "ticket": ticket})
            if path == "/api/remove":
                try:
                    if not MANAGER.remove(body.get("id", "")):
                        return self._json({"error": "that one is still going"}, 409)
                except KeyError:
                    return self._json({"error": "no such job"}, 404)
                _sweep_cookies()
                return self._json({"ok": True})
            if path == "/api/cleanup":
                found = core.leftovers(prefs.out_dir(SETTINGS))
                n = core.trash([p for p, _ in found])
                return self._json({"trashed": n, "bytes": sum(b for _, b in found)})
            if path == "/api/clear":
                n = MANAGER.clear_finished()
                _sweep_cookies()
                return self._json({"removed": n})
            if path == "/api/watch":
                global NOTIFY
                if "notify" in body:
                    NOTIFY = bool(body["notify"])
                if "opts" in body and isinstance(body["opts"], dict):
                    WATCH_OPTS.clear()
                    WATCH_OPTS.update(body["opts"])
                if "enabled" in body:
                    if not clipboard.available():
                        return self._json({"error": "no clipboard tool available"}, 400)
                    WATCHER.start() if body["enabled"] else WATCHER.stop()
                return self._json({"watching": WATCHER.enabled, "notify": NOTIFY,
                                   "clipboard": clipboard.available()})
            if path == "/api/focus":
                # A second launch asks the running instance to come forward
                # instead of starting a rival engine.
                if FOCUS_HOOK:
                    FOCUS_HOOK()
                    return self._json({"focused": True})
                return self._json({"focused": False})
            if path == "/api/settings":
                return self._json(_apply_settings({**SETTINGS, **body}, persist=True))
            if path == "/api/update-engine":
                # Reaches the network and can take a few seconds; the UI says so
                # while it runs. ThreadingHTTPServer keeps the rest responsive.
                from . import engine_update

                try:
                    return self._json(engine_update.update())
                except OSError as e:
                    raise ValueError(f"could not reach PyPI ({e})") from e
            if path == "/api/reveal":
                job = MANAGER.get(body.get("id", ""))
                if not job:
                    return self._json({"error": "no such job"}, 404)
                # No filename yet (or the file is gone) still has a useful
                # answer: show the folder it was going to land in.
                target = job.filename if job.filename else job.opts.out_dir
                _reveal(target or core.DEFAULT_DIR)
                return self._json({"ok": True})
            if path == "/api/open":
                job = MANAGER.get(body.get("id", ""))
                if not job or not job.filename or not os.path.isfile(job.filename):
                    return self._json({"error": "that file is not there any more"}, 404)
                _open(job.filename)
                return self._json({"ok": True})
            if path == "/api/retry":
                # Re-run a job exactly as it was first submitted. yt-dlp resumes
                # from whatever partial file is still on disk, so a retry after a
                # stall or a cancel picks up rather than starting over.
                job = MANAGER.get(body.get("id", ""))
                if not job:
                    return self._json({"error": "no such job"}, 404)
                if job.status in ("queued", "probing", "downloading", "processing"):
                    return self._json({"error": "that one is still going"}, 409)
                # Sign-in and proxy may have been set since it failed; that is
                # usually the point of retrying, so take the current values.
                fixes = {k: str(body[k]) for k in ("cookies_from_browser", "proxy") if k in body}
                new = MANAGER.submit(job.url, dataclasses.replace(job.opts, **fixes))
                new.tries = job.tries + 1
                MANAGER.remove(job.id)  # the retry replaces it, not sits beside it
                _sweep_cookies()  # keeps the file: the new job still uses it
                return self._json({"id": new.id})
        except core.DrmProtected as e:
            return self._json({"error": f"DRM-protected: {e}", "drm": True}, 422)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": core._clean(str(e)) or type(e).__name__}, 500)
        self._json({"error": "not found"}, 404)

    def _static(self, path: str) -> None:
        """Serve the built UI: index.html plus whatever Vite emitted alongside it."""
        rel = path.lstrip("/") or "index.html"
        full = os.path.normpath(os.path.join(WEB_DIR, rel))
        # normpath collapses "..", so this catches any attempt to walk out of the
        # web root before the file is ever opened.
        if full != WEB_DIR and not full.startswith(WEB_DIR + os.sep):
            return self._json({"error": "not found"}, 404)
        if os.path.isdir(full):
            full = os.path.join(full, "index.html")
        if not os.path.isfile(full):
            if rel == "index.html":
                return self._send(
                    503,
                    b"The UI has not been built yet. Run: mise run ui:build",
                    "text/plain; charset=utf-8",
                )
            return self._json({"error": "not found"}, 404)

        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in (
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ):
            ctype += "; charset=utf-8"
        with open(full, "rb") as fh:
            self._send(200, fh.read(), ctype)


def _launch(argv: list[str], fallback: str) -> None:
    """Hand a path to the desktop. A missing opener is a message, not a 500."""
    try:
        if sys.platform == "win32":
            os.startfile(fallback)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        raise ValueError(f"could not open that ({e.strerror or e})") from e


# cookies_from_browser names -> macOS app names.
BROWSER_APPS = {"chrome": "Google Chrome", "brave": "Brave Browser", "edge": "Microsoft Edge",
                "firefox": "Firefox", "safari": "Safari", "chromium": "Chromium", "opera": "Opera",
                "vivaldi": "Vivaldi"}


def _installed(app: str) -> bool:
    """Whether macOS can find an app by name (`open -Ra` checks without launching)."""
    try:
        return subprocess.run(["open", "-Ra", app], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@functools.cache
def installed_browsers() -> list[str]:
    """cookies_from_browser names of the browsers on this Mac, best first."""
    if sys.platform != "darwin":
        return []
    return [b for b, app in BROWSER_APPS.items() if _installed(app)]


def _open_page(url: str, browser: str) -> str:
    """Open a web page in the named browser, or the first one installed.

    Returns the browser used ("" for the system default), so the UI can take
    that browser's cookies. Opening a browser that isn't there used to fail
    silently.
    """
    if sys.platform == "darwin":
        for b in [browser.lower()] + [b for b in BROWSER_APPS if b != browser.lower()]:
            app = BROWSER_APPS.get(b)
            if app and _installed(app):
                _launch(["open", "-a", app, url], url)
                return b
    webbrowser.open(url)
    return ""


def _open(path: str) -> None:
    """Open a finished file in whatever app handles it."""
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    _launch([opener, path], path)


def _reveal(path: str) -> None:
    is_file = os.path.isfile(path)
    folder = os.path.dirname(path) if is_file else path
    if sys.platform == "darwin":
        _launch(["open", "-R", path] if is_file else ["open", folder], folder)
    else:
        _launch(["xdg-open", folder], folder)


def start(host: str = "127.0.0.1", port: int = 8719,
          resume: bool | None = None, watch: bool | None = None):
    """Serve on a background thread. Returns (httpd, url, requeued).

    `resume` and `watch` default to whatever the saved settings say; passing a
    value overrides them for this run, which is what the CLI flags do.

    The port is fixed by preference, so the ?url= handoff keeps working across
    restarts. If something already holds it — usually a second copy of vidgrab —
    we take any free port rather than refuse to start.
    """
    # Before anything touches the queue: one engine per machine, or two copies
    # resume the same jobs into the same folder and race over the same .part
    # files.
    if not LOCK.acquire():
        held = LOCK.peek()
        raise singleton.AlreadyRunning(held.get("url", ""), held.get("pid", 0))

    saved = prefs.load()
    if resume is None:
        resume = bool(saved["resume_on_launch"])
    if watch:
        saved["watch_clipboard"] = True
    _apply_settings(saved)

    try:
        httpd = ThreadingHTTPServer((host, port), Handler)
    except OSError:
        httpd = ThreadingHTTPServer((host, 0), Handler)
    requeued = state.restore(MANAGER, resume=resume)
    _sweep_cookies()
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://{host}:{httpd.server_address[1]}/"
    LOCK.write(url=url, port=httpd.server_address[1])
    return httpd, url, requeued


def stop(httpd) -> None:
    """Shut the server down and write the queue out. Safe to call twice."""
    WATCHER.stop()
    try:
        httpd.shutdown()
        httpd.server_close()
    except Exception:  # noqa: BLE001 - shutting down must not raise
        pass
    state.save(MANAGER)
    LOCK.release()


def banner(url: str, requeued: int, watch: bool | None = None) -> str:
    if watch is None:
        watch = WATCHER.enabled
    lines = [
        f"vidgrab ui  {url}",
        f"engine      yt-dlp {core.engine_info()['yt_dlp']}"
        + ("" if core.have_ffmpeg() else "   [!] ffmpeg missing: merging/audio-convert disabled"),
    ]
    if requeued:
        lines.append(f"resumed     {requeued} unfinished job(s) from {state.QUEUE_FILE}")
    if watch:
        lines.append("clipboard   watching — copy a URL to queue it")
    lines.append(f"saving to   {core.DEFAULT_DIR}")
    return "\n".join(lines)


def serve(host: str = "127.0.0.1", port: int = 8719, open_browser: bool = True,
          resume: bool | None = None, watch: bool | None = None) -> None:
    try:
        httpd, url, requeued = start(host, port, resume=resume, watch=watch)
    except singleton.AlreadyRunning as e:
        print(f"vidgrab is already running at {e.url or 'an unknown port'}", flush=True)
        if open_browser and e.url:
            webbrowser.open(e.url)
        return
    # flush: when stdout is a log file it is block-buffered, and a SIGTERM would
    # otherwise discard everything printed at startup.
    print(banner(url, requeued) + "\nctrl-c to stop", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        stop(httpd)
