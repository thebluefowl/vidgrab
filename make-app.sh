#!/usr/bin/env bash
# Build the macOS app (SwiftUI, in macos/) and optionally install it.
#
#   ./make-app.sh            build macos/build/VidGrab.app
#   ./make-app.sh --install  build, then copy into /Applications
#
# The app runs the engine from this checkout's .venv, so keep the checkout.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ "$(uname -s)" = Darwin ] || { echo "macOS only; elsewhere use ./vidgrab.sh get <URL>" >&2; exit 1; }

"$here/macos/build.sh"

if [ "${1:-}" = "--install" ]; then
  rm -rf /Applications/VidGrab.app
  cp -R "$here/macos/build/VidGrab.app" /Applications/
  echo "installed /Applications/VidGrab.app"
fi
