"""Local web UI. Stdlib HTTP server, no framework, binds to 127.0.0.1 only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import clipboard, core, notify, state

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")

NOTIFY = True  # toggled from the UI


def _on_finish(job: core.Job) -> None:
    if not NOTIFY:
        return
    if job.status == "done":
        notify.send("Download finished", job.title)
    elif job.status == "error":
        notify.send("Download failed", f"{job.title}: {job.error}")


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
    o.out_dir = os.path.expanduser(o.out_dir or core.DEFAULT_DIR)
    if o.section:
        core.parse_section(o.section)  # fail here, not mid-download
    return o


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

    # -- routes
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._file("index.html", "text/html; charset=utf-8")
        if path == "/api/jobs":
            return self._json({"jobs": MANAGER.list()})
        if path == "/api/engine":
            info = core.engine_info()
            info["clipboard"] = clipboard.available()
            info["watching"] = WATCHER.enabled
            info["notify"] = NOTIFY
            return self._json(info)
        self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self._body()
        try:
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
            if path == "/api/clear":
                return self._json({"removed": MANAGER.clear_finished()})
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
            if path == "/api/reveal":
                job = MANAGER.get(body.get("id", ""))
                target = (job.filename if job and job.filename else None) or (
                    job.opts.out_dir if job else core.DEFAULT_DIR
                )
                _reveal(target)
                return self._json({"ok": True})
        except core.DrmProtected as e:
            return self._json({"error": f"DRM-protected: {e}", "drm": True}, 422)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": core._clean(str(e)) or type(e).__name__}, 500)
        self._json({"error": "not found"}, 404)

    def _file(self, name: str, ctype: str) -> None:
        p = os.path.join(WEB_DIR, name)
        if not os.path.isfile(p):
            return self._json({"error": f"missing {name}"}, 404)
        with open(p, "rb") as fh:
            self._send(200, fh.read(), ctype)


def _reveal(path: str) -> None:
    is_file = os.path.isfile(path)
    folder = os.path.dirname(path) if is_file else path
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path] if is_file else ["open", folder])
    elif sys.platform.startswith("linux"):
        subprocess.Popen(["xdg-open", folder])
    elif sys.platform == "win32":
        os.startfile(folder)  # type: ignore[attr-defined]


def serve(host: str = "127.0.0.1", port: int = 8719, open_browser: bool = True,
          resume: bool = True, watch: bool = False) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    requeued = state.restore(MANAGER, resume=resume)
    lines = [
        f"vidgrab ui  {url}",
        f"engine      yt-dlp {core.engine_info()['yt_dlp']}"
        + ("" if core.have_ffmpeg() else "   [!] ffmpeg missing: merging/audio-convert disabled"),
    ]
    if requeued:
        lines.append(f"resumed     {requeued} unfinished job(s) from {state.QUEUE_FILE}")
    if watch:
        WATCHER.start()
        lines.append("clipboard   watching — copy a URL to queue it")
    lines.append(f"saving to   {core.DEFAULT_DIR}")
    lines.append("ctrl-c to stop")
    # flush: when stdout is a log file it is block-buffered, and a SIGTERM would
    # otherwise discard everything printed at startup.
    print("\n".join(lines), flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        httpd.server_close()
