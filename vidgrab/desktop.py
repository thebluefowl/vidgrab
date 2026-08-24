"""Native window around the local UI.

The page is exactly what `vidgrab ui` serves in a browser; pywebview wraps it in
a real window so there is no tab, no address bar and no visible port. The HTTP
server still runs — it is how the window talks to the download engine — but it
is bound to 127.0.0.1 and started and stopped with the window.
"""

from __future__ import annotations

import os
import sys

from . import core, server, singleton


def _focus(url: str) -> bool:
    """Ask a running instance to raise its window. False if it did not answer."""
    if not url:
        return False
    import urllib.error
    import urllib.request

    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/api/focus", data=b"{}",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError):
        return False

# Matches the UI's dark --bg, so the window does not flash white before the page
# paints. A light-mode user sees one dark frame; the reverse would be a glare.
BACKGROUND = "#16191b"


APP_NAME = "vidgrab"


def _name_the_app() -> None:
    """Make macOS call this vidgrab rather than Python.

    A frozen .app gets its name from CFBundleName in Info.plist. Run from
    source there is no bundle, so the menu bar shows "Python" and the items read
    "About", "Hide" and "Quit" with nothing after them. Writing the name into
    the main bundle's info dictionary fixes both, but only if it happens before
    AppKit builds the application menu.
    """
    if sys.platform != "darwin":
        return
    try:
        from Foundation import NSBundle

        bundle = NSBundle.mainBundle()
        info = bundle.localizedInfoDictionary() or bundle.infoDictionary()
        if info is not None:
            info.setdefault("CFBundleName", APP_NAME)
            info.setdefault("CFBundleDisplayName", APP_NAME)
    except Exception:  # noqa: BLE001 - cosmetic; never worth failing a launch
        pass

    # The bold name in the menu bar comes from the process when there is no
    # bundle to read it from, which is the case running from source.
    try:
        import AppKit

        AppKit.NSProcessInfo.processInfo().setProcessName_(APP_NAME)
    except Exception:  # noqa: BLE001
        pass


def _name_the_menu() -> None:
    """Put the app's name into the menu items AppKit leaves generic."""
    if sys.platform != "darwin":
        return
    try:
        import AppKit

        menu = AppKit.NSApp.mainMenu()
        if not menu or not menu.numberOfItems():
            return
        menu.itemAtIndex_(0).setTitle_(APP_NAME)
        app_menu = menu.itemAtIndex_(0).submenu()
        if not app_menu:
            return
        app_menu.setTitle_(APP_NAME)
        # These read "About" / "Hide" / "Quit" with no subject otherwise.
        for i in range(app_menu.numberOfItems()):
            item = app_menu.itemAtIndex_(i)
            title = item.title()
            if title in ("About", "Hide", "Quit"):
                item.setTitle_(f"{title} {APP_NAME}")
    except Exception:  # noqa: BLE001 - cosmetic
        pass


def _inset_titlebar(window) -> bool:
    """Let the page run under a transparent title bar, macOS style.

    pywebview's own `frameless` would do the transparency but also hides the
    close, minimise and zoom buttons, which is not a trade worth making. Doing
    it directly keeps the traffic lights — and keeps the title bar itself, so
    AppKit still handles dragging and double-click-to-zoom for free.

    Best effort: if any of this fails the window is simply an ordinary one.
    """
    if sys.platform != "darwin":
        return False
    try:
        import AppKit
        from webview.platforms.cocoa import BrowserView

        host = BrowserView.instances.get(window.uid)
        native = getattr(host, "window", None)
        if native is None:
            return False

        native.setTitlebarAppearsTransparent_(True)
        native.setTitleVisibility_(AppKit.NSWindowTitleHidden)
        # Content extends the full height, up behind the title bar.
        native.setStyleMask_(native.styleMask() | AppKit.NSFullSizeContentViewWindowMask)
        return True
    except Exception:  # noqa: BLE001 - a plain window is an acceptable outcome
        return False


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
    # Before webview is imported and AppKit builds the application menu, or the
    # menu bar keeps whatever name it read at startup.
    _name_the_app()

    try:
        import webview
    except ImportError:
        print("pywebview is not installed — run: mise run install\n"
              "Or use the browser UI instead: vidgrab ui", file=sys.stderr)
        return 1

    try:
        httpd, url, requeued = server.start(resume=resume, watch=watch)
    except singleton.AlreadyRunning as e:
        # Bring the window that already exists forward rather than starting a
        # second engine on the same queue.
        if _focus(e.url):
            print("vidgrab is already open", flush=True)
        else:
            print(f"vidgrab is already running at {e.url or 'an unknown port'}",
                  file=sys.stderr)
        return 0

    print(server.banner(url, requeued), flush=True)
    if not core.have_ffmpeg():
        print("[!] ffmpeg missing: merging and audio conversion are disabled", file=sys.stderr)

    api = Api()
    try:
        # Let a later launch raise this window instead of opening another.
        server.FOCUS_HOOK = lambda: (api.window.restore(), api.window.show())
        api.window = webview.create_window(
            "vidgrab",
            # app=1 tells the page it is in a window rather than a browser tab,
            # before first paint. Waiting for pywebview to inject its own object
            # would mean laying out twice.
            url + "?app=1",
            js_api=api,
            width=880,
            height=820,
            min_size=(560, 520),
            background_color=BACKGROUND,
            text_select=True,
        )
        # Has to run once the native window exists, which is just before the
        # page is shown.
        def _dress_window(w=api.window):
            _inset_titlebar(w)
            _name_the_menu()

        api.window.events.before_show += _dress_window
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
