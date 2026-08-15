#!/usr/bin/env bash
# One-shot setup: installs every missing dependency (mise included), then starts
# the UI. Safe to re-run; it only installs what is actually absent.
#
#   ./install.sh          set up, then open the UI
#   ./install.sh --no-run set up and exit
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"
run_after=1
[ "${1:-}" = "--no-run" ] && run_after=0

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[!]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[x]\033[0m %s\n' "$*" >&2; exit 1; }
has()  { command -v "$1" >/dev/null 2>&1; }

# ---------------------------------------------------------------- package manager
pm=""
if has brew; then pm=brew
elif has apt-get; then pm=apt
elif has dnf; then pm=dnf
elif has pacman; then pm=pacman
elif has zypper; then pm=zypper
fi

pm_install() {  # pm_install <pkg…> — best effort, never fatal
  [ -n "$pm" ] || { warn "no supported package manager; install manually: $*"; return 1; }
  case "$pm" in
    brew)   brew install "$@" ;;
    apt)    sudo apt-get update -qq && sudo apt-get install -y "$@" ;;
    dnf)    sudo dnf install -y "$@" ;;
    pacman) sudo pacman -S --needed --noconfirm "$@" ;;
    zypper) sudo zypper install -y "$@" ;;
  esac
}

# ---------------------------------------------------------------- mise
if ! has mise && [ ! -x "$HOME/.local/bin/mise" ]; then
  say "installing mise"
  if [ "$pm" = brew ]; then
    brew install mise
  else
    has curl || die "need curl (or brew) to install mise"
    curl -fsSL https://mise.run | sh
  fi
fi

MISE="$(command -v mise || echo "$HOME/.local/bin/mise")"
[ -x "$MISE" ] || die "mise install failed"
say "mise $("$MISE" --version | head -1)"

# ---------------------------------------------------------------- toolchain
say "installing python, uv and ffmpeg via mise"
"$MISE" trust -q "$here" >/dev/null
"$MISE" install

# ffmpeg muxes multi-file variants (separate video+audio tracks). mise provides it,
# but fall back to the system package manager if that plugin misbehaves.
if ! "$MISE" exec -- sh -c 'command -v ffmpeg' >/dev/null 2>&1; then
  warn "ffmpeg missing from the mise toolchain, trying $pm"
  pm_install ffmpeg || warn "no ffmpeg: video+audio merging and audio conversion stay off"
fi

# ---------------------------------------------------------------- aria2 (optional)
if ! has aria2c; then
  say "installing aria2 (multi-connection downloads, big speed win)"
  pm_install aria2 || warn "no aria2c: falling back to the native downloader"
fi

# ---------------------------------------------------------------- python deps
say "creating .venv and installing yt-dlp and the window toolkit"
"$MISE" run install

# ---------------------------------------------------------------- ui
say "building the UI"
"$MISE" run ui:build

say "checking engine"
"$MISE" run doctor || die "engine check failed"

cat <<EOF

Ready.

  mise run app                   the desktop window
  ./run.sh                       the browser UI
  mise run get -- <URL>          command line
  mise run bundle                build dist/vidgrab.app (macOS)
  mise run update                refresh yt-dlp extractors

EOF

if [ "$run_after" = 1 ]; then
  say "opening the app"
  exec "$MISE" run app
fi
