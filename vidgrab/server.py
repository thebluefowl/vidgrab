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

from . import core

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
MANAGER = core.Manager(workers=3)


def _options_from(payload: dict) -> core.Options:
    o = core.Options()
    for k, v in payload.items():
        if k in ("url", "urls"):
            continue
        if hasattr(o, k) and v is not None and v != "":
            cur = getattr(o, k)
            if isinstance(cur, bool):
                v = bool(v)
            elif isinstance(cur, int) and not isinstance(cur, bool):
                v = int(v)
            setattr(o, k, v)
    o.out_dir = os.path.expanduser(o.out_dir or core.DEFAULT_DIR)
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
            return self._json(core.engine_info())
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
            if path == "/api/reveal":
                job = MANAGER.get(body.get("id", ""))
                target = (job.filename if job and job.filename else None) or (
                    job.opts.out_dir if job else core.DEFAULT_DIR
                )
                _reveal(target)
                return self._json({"ok": True})
        except core.DrmProtected as e:
            return self._json({"error": f"DRM-protected: {e}", "drm": True}, 422)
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


def serve(host: str = "127.0.0.1", port: int = 8719, open_browser: bool = True) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print(f"vidgrab ui  {url}")
    print(f"engine      yt-dlp {core.engine_info()['yt_dlp']}"
          + ("" if core.have_ffmpeg() else "   [!] ffmpeg missing: merging/audio-convert disabled"))
    print(f"saving to   {core.DEFAULT_DIR}\nctrl-c to stop")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        httpd.server_close()
