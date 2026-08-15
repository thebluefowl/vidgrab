#!/usr/bin/env bash
# Build vidgrab.app — a real, self-contained desktop app: native window, Python
# and yt-dlp bundled inside, no venv and no terminal needed.
#
#   ./make-app.sh            build into dist/
#   ./make-app.sh --install  build, then copy into /Applications
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"

[ "$(uname -s)" = Darwin ] || { echo "macOS only; elsewhere run ./run.sh" >&2; exit 1; }

MISE="$(command -v mise || echo "$HOME/.local/bin/mise")"
[ -x "$MISE" ] || { echo "mise not found — run ./install.sh first" >&2; exit 1; }

# ---------------------------------------------------------------- icon
# sips reads the SVG and iconutil packs the sizes; both ship with macOS, so the
# icon needs no design tooling and no checked-in binary.
icns="packaging/vidgrab.icns"
if [ ! -f "$icns" ] || [ packaging/icon.svg -nt "$icns" ]; then
  echo "==> rendering icon"
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  if sips -s format png packaging/icon.svg --out "$tmp/icon.png" >/dev/null 2>&1; then
    iconset="$tmp/vidgrab.iconset"
    mkdir -p "$iconset"
    for s in 16 32 64 128 256 512; do
      sips -z "$s" "$s" "$tmp/icon.png" --out "$iconset/icon_${s}x${s}.png" >/dev/null 2>&1
      sips -z $((s * 2)) $((s * 2)) "$tmp/icon.png" \
        --out "$iconset/icon_${s}x${s}@2x.png" >/dev/null 2>&1
    done
    iconutil -c icns "$iconset" -o "$icns" >/dev/null 2>&1 || true
  fi
  [ -f "$icns" ] || echo "[!] icon render failed; building with the default icon" >&2
fi

# ---------------------------------------------------------------- ui
# vidgrab/web is the Vite build output, and it is what PyInstaller embeds. It is
# a build artifact, so a fresh clone has to produce it before freezing.
echo "==> building the UI"
"$MISE" run ui:build

# ---------------------------------------------------------------- build
echo "==> freezing with PyInstaller"
"$MISE" exec -- python -m PyInstaller vidgrab.spec --noconfirm --clean --log-level WARN

app="dist/vidgrab.app"
[ -d "$app" ] || { echo "build produced no $app" >&2; exit 1; }

# Ad-hoc signature. Unsigned bundles that were assembled rather than downloaded
# still trip Gatekeeper on first launch; this is enough for a locally built app.
echo "==> signing (ad-hoc)"
codesign --force --deep --sign - "$app" >/dev/null 2>&1 || \
  echo "[!] ad-hoc signing failed; right-click → Open on first launch" >&2

echo "built $app"

if [ "${1:-}" = "--install" ]; then
  rm -rf /Applications/vidgrab.app
  cp -R "$app" /Applications/
  echo "installed /Applications/vidgrab.app"
fi

cat <<'EOF'

Double-click the app to open the window. ffmpeg and aria2c are still looked up
on PATH — the app finds them if they are installed, and says so if ffmpeg is not.

The same binary is still a CLI:
  dist/vidgrab.app/Contents/MacOS/vidgrab get <URL>
EOF
