#!/bin/bash
# Builds macos/build/VidGrab.app (ad-hoc signed). Nothing is installed anywhere.
# It runs the engine from this checkout's .venv; release.sh makes a standalone copy.
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(cd .. && pwd)"
APP=build/VidGrab.app
rm -rf "$APP" && mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" .build

# SwiftPM first. This Mac's Command Line Tools have a swift-package that fails to
# launch (dyld: BuildServerProtocol) and a Swift 6.3 compiler with a newer default
# SDK, so fall back to calling swiftc directly against the 26 SDK.
if swift build -c release >/dev/null 2>&1; then
  cp "$(swift build -c release --show-bin-path)/Vidgrab" "$APP/Contents/MacOS/VidGrab"
else
  echo "swift build unavailable; using swiftc"
  SDK="${SDK:-/Library/Developer/CommandLineTools/SDKs/MacOSX26.sdk}"
  swiftc -O -swift-version 5 -parse-as-library -sdk "$SDK" -target arm64-apple-macosx15.0 \
    Sources/Vidgrab/*.swift -o "$APP/Contents/MacOS/VidGrab"
fi

# Icon: packaging/icon.png -> .icns
IS=.build/vidgrab.iconset; rm -rf "$IS" && mkdir -p "$IS"
for s in 16 32 128 256 512; do
  sips -z $s $s "$REPO/packaging/icon.png" --out "$IS/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$REPO/packaging/icon.png" --out "$IS/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$IS" -o "$APP/Contents/Resources/VidGrab.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>VidGrab</string>
  <key>CFBundleDisplayName</key><string>VidGrab</string>
  <key>CFBundleIdentifier</key><string>app.vidgrab.mac</string>
  <key>CFBundleExecutable</key><string>VidGrab</string>
  <key>CFBundleIconFile</key><string>VidGrab</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.1.2</string>
  <key>CFBundleVersion</key><string>3</string>
  <key>LSMinimumSystemVersion</key><string>15.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSPrincipalClass</key><string>NSApplication</string>
$( [ -z "${RELEASE:-}" ] && echo "  <key>VidgrabRepo</key><string>$REPO</string>" )
</dict></plist>
PLIST

codesign --force --sign - "$APP" >/dev/null
echo "built $PWD/$APP"
