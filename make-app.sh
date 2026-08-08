#!/usr/bin/env bash
# Build vidgrab.app — a double-clickable launcher for the UI, no terminal needed.
# Pass --install to also copy it into /Applications.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"

[ "$(uname -s)" = Darwin ] || { echo "macOS only; elsewhere use ./run.sh" >&2; exit 1; }

app="$here/vidgrab.app"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"

cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>vidgrab</string>
  <key>CFBundleDisplayName</key><string>vidgrab</string>
  <key>CFBundleIdentifier</key><string>dev.thebluefowl.vidgrab</string>
  <key>CFBundleVersion</key><string>0.1.0</string>
  <key>CFBundleShortVersionString</key><string>0.1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>vidgrab</string>
  <key>CFBundleIconFile</key><string>vidgrab</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <!-- Background app: no dock bounce, no window of its own. The UI is a browser tab. -->
  <key>LSUIElement</key><true/>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

# The launcher: reuse the running server if there is one, otherwise start it.
cat > "$app/Contents/MacOS/vidgrab" <<LAUNCHER
#!/usr/bin/env bash
set -euo pipefail
repo="$here"
port=8719
url="http://127.0.0.1:\$port/"

notify() { osascript -e "display notification \"\$1\" with title \"vidgrab\"" >/dev/null 2>&1 || true; }

if curl -fsS --max-time 1 "\${url}api/engine" >/dev/null 2>&1; then
  open "\$url"; exit 0
fi

cd "\$repo"
mkdir -p "\$HOME/Library/Logs"
log="\$HOME/Library/Logs/vidgrab.log"

if [ ! -x "\$repo/.venv/bin/python" ]; then
  notify "First run: installing dependencies…"
  # Needs a terminal for sudo prompts and progress, so hand it to Terminal.app.
  open -a Terminal "\$repo/install.sh"
  exit 0
fi

notify "Starting…"
mise="\$(command -v mise || echo "\$HOME/.local/bin/mise")"
if [ -x "\$mise" ]; then
  "\$mise" exec -- "\$repo/.venv/bin/python" -m vidgrab ui --no-browser --watch >>"\$log" 2>&1 &
else
  "\$repo/.venv/bin/python" -m vidgrab ui --no-browser --watch >>"\$log" 2>&1 &
fi

for _ in \$(seq 1 40); do
  sleep 0.25
  curl -fsS --max-time 1 "\${url}api/engine" >/dev/null 2>&1 && break
done
open "\$url"
LAUNCHER
chmod +x "$app/Contents/MacOS/vidgrab"

# Icon: a plain download glyph, rendered without any external assets.
tmp="$(mktemp -d)"
cat > "$tmp/icon.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024">
  <rect width="1024" height="1024" rx="220" fill="#16191f"/>
  <path d="M512 210v420M512 630l-150-150M512 630l150-150" stroke="#4c8dff"
        stroke-width="72" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  <rect x="270" y="720" width="484" height="72" rx="36" fill="#3ecf8e"/>
</svg>
SVG
if command -v qlmanage >/dev/null && command -v iconutil >/dev/null; then
  set +e
  sips -s format png "$tmp/icon.svg" --out "$tmp/icon.png" >/dev/null 2>&1
  if [ -f "$tmp/icon.png" ]; then
    iconset="$tmp/vidgrab.iconset"; mkdir -p "$iconset"
    for s in 16 32 64 128 256 512; do
      sips -z $s $s "$tmp/icon.png" --out "$iconset/icon_${s}x${s}.png" >/dev/null 2>&1
      sips -z $((s*2)) $((s*2)) "$tmp/icon.png" --out "$iconset/icon_${s}x${s}@2x.png" >/dev/null 2>&1
    done
    iconutil -c icns "$iconset" -o "$app/Contents/Resources/vidgrab.icns" >/dev/null 2>&1
  fi
  set -e
fi
rm -rf "$tmp"

touch "$app"
echo "built $app"

if [ "${1:-}" = "--install" ]; then
  rm -rf /Applications/vidgrab.app
  cp -R "$app" /Applications/
  echo "installed /Applications/vidgrab.app"
fi

cat <<EOF

Double-click vidgrab.app to open the UI. It starts the server if it is not
already running, watches your clipboard, and reuses the running one otherwise.
Logs: ~/Library/Logs/vidgrab.log
EOF
