# PyInstaller build of the desktop app.  Build it with ./make-app.sh, which
# renders the icon first and then runs `pyinstaller vidgrab.spec`.
#
# Two packages need collecting whole rather than following imports:
#   yt_dlp  — extractors are imported by name at runtime, so a static scan of
#             the import graph finds almost none of them.
#   webview — the platform backend (Cocoa here) is chosen at runtime too.
import os
import sys

from PyInstaller.utils.hooks import collect_all

IS_MAC = sys.platform == "darwin"
IS_WINDOWS = sys.platform == "win32"


def _icon():
    """The icon for this platform, if one has been generated.

    make-app.sh renders the .icns from packaging/icon.svg with sips and
    iconutil, both macOS-only. Elsewhere the build simply goes without rather
    than failing.
    """
    candidate = "packaging/vidgrab.ico" if IS_WINDOWS else "packaging/vidgrab.icns"
    return candidate if os.path.exists(candidate) else None

datas = [("vidgrab/web", "web")]
binaries = []
hiddenimports = []

# yt_dlp_ejs ships the JS for YouTube challenges as data; curl_cffi has a native lib.
for pkg in ("yt_dlp", "yt_dlp_ejs", "curl_cffi", "webview"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

VERSION = "0.1.0"

a = Analysis(
    ["packaging/vidgrab_main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    # Pulled in by yt-dlp's optional features and by setuptools; none are used
    # here, and each costs tens of megabytes.
    excludes=["tkinter", "test", "unittest", "pydoc_data"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="vidgrab",
    debug=False,
    strip=False,
    upx=False,
    # A windowed build still writes to stdout when the inner binary is run from
    # a terminal, so `vidgrab.app/Contents/MacOS/vidgrab get URL` keeps working.
    # On Windows a windowed build has no console at all, which would silence the
    # CLI subcommands entirely, so there it stays a console app.
    console=IS_WINDOWS,
    icon=_icon(),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="vidgrab",
)

# Only macOS gets an app bundle. PyInstaller makes BUNDLE a no-op elsewhere, so
# Windows and Linux stop at COLLECT and end up with a dist/vidgrab/ directory
# holding the executable.
app = BUNDLE(
    coll,
    name="vidgrab.app",
    icon=_icon(),
    bundle_identifier="dev.thebluefowl.vidgrab",
    version=VERSION,
    info_plist={
        "CFBundleName": "vidgrab",
        "CFBundleDisplayName": "vidgrab",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "LSMinimumSystemVersion": "11.0",
        "NSHighResolutionCapable": True,
        # The window is the app now, so it belongs in the Dock — unlike the old
        # bundle, which was a background launcher for a browser tab.
        "LSUIElement": False,
        # The window loads its page from the app's own server on 127.0.0.1 over
        # plain HTTP, which App Transport Security blocks without this.
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
    },
)
