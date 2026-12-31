#!/bin/bash
# Builds a standalone VidGrab.app (Apple Silicon) with its own Python and engine,
# signed, notarized by Apple and packed as macos/build/VidGrab-<version>-arm64.dmg.
# Needs uv and a uv-managed CPython 3.12 (`uv python install 3.12`).
# Signing needs a "Developer ID Application" certificate in the keychain and notary
# credentials saved with `xcrun notarytool store-credentials vidgrab`.
# SIGN_ID=- makes an ad-hoc signed build for local testing and skips notarization.
# ffmpeg (merging) and deno (YouTube) are not bundled: the app downloads them on first launch.
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(cd .. && pwd)"
APP=build/VidGrab.app
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$REPO/pyproject.toml")"
UV="${UV:-$(command -v uv)}"
export SIGN_ID="${SIGN_ID:-Developer ID Application}"
NOTARY_PROFILE="${NOTARY_PROFILE:-vidgrab}"

# sign <path…>: hardened runtime and a timestamp, which notarization requires.
# Retries, because Apple's timestamp server sometimes doesn't answer.
sign() {
  local opts=(--options runtime --timestamp)
  [ "$SIGN_ID" = - ] && opts=(--timestamp=none)
  for _ in 1 2 3; do codesign --force "${opts[@]}" --sign "$SIGN_ID" "$@" 2>/dev/null && return; sleep 3; done
  codesign --force "${opts[@]}" --sign "$SIGN_ID" "$@"
}
export -f sign

# notarize <zip or dmg>: Apple scans it for malware; print its report if it says no.
notarize() {
  local out id
  out="$(xcrun notarytool submit "$1" --keychain-profile "$NOTARY_PROFILE" --wait --output-format json)" || true
  if [ "$(printf '%s' "$out" | plutil -extract status raw -o - - 2>/dev/null)" != Accepted ]; then
    echo "notarization of $1 failed: $out" >&2
    id="$(printf '%s' "$out" | plutil -extract id raw -o - - 2>/dev/null)" &&
      xcrun notarytool log "$id" --keychain-profile "$NOTARY_PROFILE" >&2
    exit 1
  fi
  echo "notarized $(basename "$1")"
}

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
strip -S "$APP/Contents/MacOS/VidGrab"  # debug entries name the source folder
# Compile everything now: Python would otherwise write these files into the app at run
# time, which breaks its signature. unchecked-hash keeps them valid whatever the file dates.
"$PY/bin/python3" -B -m compileall -q -j 0 --invalidation-mode unchecked-hash -s "$PY" -p /python "$PY/lib/python3.12"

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

# Sign from the inside out: every binary in the bundled Python, then the app.
# Several at once, because each signature waits on the timestamp server.
find "$PY" -type f -print0 | xargs -0 file | sed -n 's/: *Mach-O.*//p' | tr '\n' '\0' |
  xargs -0 -n 1 -P 8 bash -c 'sign "$1"' _
sign "$APP"
codesign --verify --deep --strict "$APP"
# The signed engine must still load its compiled parts under the hardened runtime.
"$PY/bin/python3" -B -I -c "import ctypes, ssl, sqlite3, Foundation, curl_cffi, Cryptodome.Cipher.AES, brotli, yt_dlp; print('signed engine ok')"

DMG="build/VidGrab-$VERSION-arm64.dmg"
STAGE=$(mktemp -d)
if [ "$SIGN_ID" != - ]; then
  # The app gets its own ticket so it opens offline once it is out of the disk image.
  ditto -c -k --keepParent "$APP" "$STAGE/app.zip"
  notarize "$STAGE/app.zip"
  rm "$STAGE/app.zip"
  xcrun stapler staple -q "$APP"
fi
ditto "$APP" "$STAGE/VidGrab.app" && ln -s /Applications "$STAGE/Applications"
rm -f "$DMG" && hdiutil create -quiet -volname VidGrab -srcfolder "$STAGE" -format UDZO -ov "$DMG"
rm -rf "$STAGE"
if [ "$SIGN_ID" != - ]; then
  sign "$DMG"
  notarize "$DMG"
  xcrun stapler staple -q "$DMG"
fi
echo "built $PWD/$DMG ($(du -h "$DMG" | cut -f1))"
