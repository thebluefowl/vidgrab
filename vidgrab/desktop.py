"""Native window around the local UI.

The page is exactly what `vidgrab ui` serves in a browser; pywebview wraps it in
a real window so there is no tab, no address bar and no visible port. The HTTP
server still runs — it is how the window talks to the download engine — but it
is bound to 127.0.0.1 and started and stopped with the window.
"""

from __future__ import annotations

import os
import sys

from . import core, server

# Matches the UI's dark --bg, so the window does not flash white before the page
# paints. A light-mode user sees one dark frame; the reverse would be a glare.
BACKGROUND = "#16191b"


class Api:
    """The sliver of native behaviour the page cannot get over HTTP.

    Reachable from JavaScript as `window.pywebview.api`. It is absent in the
    browser UI, and the page checks for it before offering anything here.
    """

    def __init__(self) -> None:
        self.window = None

    def choose_folder(self, current: str = "") -> str:
        """Native folder picker. Returns "" when the user cancels."""
        import webview

        if self.window is None:
            return ""
        start = os.path.expanduser(current or core.DEFAULT_DIR)
        if not os.path.isdir(start):
            start = os.path.expanduser("~")
        picked = self.window.create_file_dialog(
            webview.FOLDER_DIALOG, directory=start, allow_multiple=False
        )
        if not picked:
            return ""
        return picked[0] if isinstance(picked, (list, tuple)) else str(picked)


def run(resume: bool | None = None, watch: bool | None = None, debug: bool = False) -> int:
    try:
        import webview
    except ImportError:
        print("pywebview is not installed — run: mise run install\n"
              "Or use the browser UI instead: vidgrab ui", file=sys.stderr)
        return 1

    httpd, url, requeued = server.start(resume=resume, watch=watch)
    print(server.banner(url, requeued), flush=True)
    if not core.have_ffmpeg():
        print("[!] ffmpeg missing: merging and audio conversion are disabled", file=sys.stderr)

    api = Api()
    try:
        api.window = webview.create_window(
            "vidgrab",
            url,
            js_api=api,
            width=880,
            height=820,
            min_size=(560, 520),
            background_color=BACKGROUND,
            text_select=True,
        )
        # Blocks until the last window closes. Anything mid-download dies with
        # the process, but the queue was persisted on every change, so the next
        # launch resumes it from the partial files yt-dlp left on disk.
        webview.start(debug=debug)
    except Exception as e:  # noqa: BLE001 - no display, no webkit, etc.
        print(f"could not open a window ({e}) — falling back to the browser UI",
              file=sys.stderr)
        import webbrowser

        webbrowser.open(url)
        try:
            input("ctrl-c or enter to stop\n")
        except (EOFError, KeyboardInterrupt):
            pass
    finally:
        server.stop(httpd)
    return 0
