# PyInstaller build of the desktop app.  Build it with ./make-app.sh, which
# renders the icon first and then runs `pyinstaller vidgrab.spec`.
#
# Two packages need collecting whole rather than following imports:
#   yt_dlp  — extractors are imported by name at runtime, so a static scan of
#             the import graph finds almost none of them.
#   webview — the platform backend (Cocoa here) is chosen at runtime too.
import os

from PyInstaller.utils.hooks import collect_all

datas = [("vidgrab/web", "web")]
binaries = []
hiddenimports = []

for pkg in ("yt_dlp", "webview"):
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
    console=False,
    icon="packaging/vidgrab.icns" if os.path.exists("packaging/vidgrab.icns") else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="vidgrab",
)

app = BUNDLE(
    coll,
    name="vidgrab.app",
    icon="packaging/vidgrab.icns" if os.path.exists("packaging/vidgrab.icns") else None,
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
