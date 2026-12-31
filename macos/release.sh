#!/bin/bash
# Builds a standalone VidGrab.app (Apple Silicon) with its own Python and engine,
# ad-hoc signed, packed as macos/build/VidGrab-<version>-arm64.dmg.
# Needs uv and a uv-managed CPython 3.12 (`uv python install 3.12`).
# ffmpeg (merging) and deno (YouTube) are not bundled: the app downloads them on first launch.
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(cd .. && pwd)"
APP=build/VidGrab.app
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$REPO/pyproject.toml")"
UV="${UV:-$(command -v uv)}"

RELEASE=1 ./build.sh >/dev/null

# uv's CPython is python-build-standalone, which runs from wherever it is copied.
# Resolve links: uv's "cpython-3.12-…" folder is a symlink, and copying the link would
# make every step below write into the user's own Python.
PY_HOME="$(cd -P "$(dirname "$(realpath "$("$UV" python find --managed-python 3.12)")")/.." && pwd)"
PY="$APP/Contents/Resources/python"
cp -R "$PY_HOME/" "$PY"
if [ -L "$PY" ] || [ ! -d "$PY/lib/python3.12" ]; then echo "bad Python copy at $PY" >&2; exit 1; fi
rm -f "$PY"/lib/python3.12/EXTERNALLY-MANAGED
"$UV" pip install --quiet --python "$PY/bin/python3" --no-cache "$REPO"

# Trim what the engine never uses.
rm -rf "$PY"/lib/python3.12/{test,idlelib,tkinter,turtledemo,ensurepip} "$PY"/lib/{tcl,tk,itcl,thread}* \
  "$PY"/lib/libtcl* "$PY"/lib/libtk* "$PY"/include "$PY"/share
# pip's command scripts carry this Mac's path in their #! line; the app runs python3 -m.
find "$PY/bin" ! -type d ! -name 'python3*' -delete
find "$PY" -name __pycache__ -type d -prune -exec rm -rf {} +
# So do the package's install record and Python's build settings. Neither is used at run time.
rm -f "$PY"/lib/python3.12/site-packages/vidgrab-*.dist-info/direct_url.json
sed -i '' "s#$HOME#/build#g" "$PY"/lib/python3.12/_sysconfigdata_*.py
install_name_tool -id @rpath/libpython3.12.dylib "$PY/lib/libpython3.12.dylib" 2>/dev/null
codesign --force --sign - "$PY/lib/libpython3.12.dylib"
strip -S "$APP/Contents/MacOS/VidGrab"  # debug entries name the source folder

# The app must start the bundled engine, not one found elsewhere.
# -B: compiled files would record this Mac's path again.
test -x "$PY/bin/python3"
"$PY/bin/python3" -B -I -c "import vidgrab, yt_dlp, Foundation; print('engine', vidgrab.__version__)"

# Licences: packaging/licenses/README.txt first, then Python, every bundled package's
# own licence files, and packaging/licenses/*.txt for code compiled into Python and curl_cffi.
N="$APP/Contents/Resources/THIRD-PARTY-NOTICES.txt"
section() { printf '\n\n==== %s ====\n\n' "$1"; cat "$2"; }
{
  cat "$REPO/packaging/licenses/README.txt"
  section "Python $("$PY/bin/python3" -B -c 'import platform; print(platform.python_version())')" "$PY/lib/python3.12/LICENSE.txt"
  for d in "$PY"/lib/python3.12/site-packages/*.dist-info; do
    find "$d" -type f \( -iname 'licen[cs]e*' -o -iname 'copying*' -o -iname 'notice*' -o -iname 'authors*' \) | sort |
      while read -r f; do section "$(basename "$d" .dist-info) — ${f#"$d"/}" "$f"; done
  done
  for f in "$REPO"/packaging/licenses/*.txt; do
    [ "$(basename "$f")" = README.txt ] || section "$(basename "$f" .txt)" "$f"
  done
} > "$N"
grep -q "mutagen" "$N" && grep -q "GNU GENERAL PUBLIC LICENSE" "$N"

if grep -rlF "$HOME" "$APP"; then echo "the files above contain this Mac's home folder path" >&2; exit 1; fi

codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
DMG="build/VidGrab-$VERSION-arm64.dmg"
STAGE=$(mktemp -d)
ditto "$APP" "$STAGE/VidGrab.app" && ln -s /Applications "$STAGE/Applications"
rm -f "$DMG" && hdiutil create -quiet -volname VidGrab -srcfolder "$STAGE" -format UDZO -ov "$DMG"
rm -rf "$STAGE"
echo "built $PWD/$DMG ($(du -h "$DMG" | cut -f1))"
