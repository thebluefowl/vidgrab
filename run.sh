#!/usr/bin/env bash
# Open the app. Runs install.sh first if anything is missing.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"

MISE="$(command -v mise || echo "$HOME/.local/bin/mise")"
if [ ! -x "$MISE" ] || [ ! -x "$here/.venv/bin/python" ]; then
  exec ./install.sh
fi
exec "$MISE" run app "$@"
