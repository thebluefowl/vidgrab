#!/usr/bin/env bash
# vidgrab launcher: bootstraps the venv on first run, then forwards args.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
venv="$here/.venv"

if [ ! -x "$venv/bin/python" ]; then
  echo "setting up venv…" >&2
  python3 -m venv "$venv"
  "$venv/bin/pip" -q install --upgrade pip "yt-dlp[default,curl-cffi]"
fi

# Keep the extractor set fresh — sites change constantly.
if [ "${1:-}" = "update" ]; then
  "$venv/bin/pip" install --upgrade "yt-dlp[default,curl-cffi]"
  exit 0
fi

exec "$venv/bin/python" -m vidgrab "${@:-app}"
