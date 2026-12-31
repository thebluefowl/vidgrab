<p align="center"><img src="packaging/icon.png" alt="VidGrab logo" width="128" height="128"></p>

<h1 align="center">VidGrab</h1>

Download streaming video from the web — progressive files, HLS (`.m3u8`), DASH (`.mpd`),
and any site yt-dlp has an extractor for. A native macOS app, a browser extension and a
CLI, all the same engine.

**DRM is out of scope.** Streams encrypted with Widevine / PlayReady / FairPlay are
detected during probe and refused before anything touches disk. Only download content
you have the right to download.

## Install

### From a release (Apple Silicon, macOS 15+)

1. Download `VidGrab-<version>-arm64.dmg` from the releases page, open it, and drag
   **VidGrab** onto **Applications**.
2. Open VidGrab. It is signed and notarized by Apple, so macOS only asks you to confirm
   the first time.
3. A setup screen offers to download ffmpeg (joins video and audio for full quality)
   and deno (needed for YouTube support), about 97 MB once. They go into
   `~/Library/Application Support/vidgrab/bin`, each checked against a pinned SHA-256.
   Copies you already have (Homebrew, etc.) are used instead, and the screen is skipped.
   `brew install aria2` is optional, for faster plain-file downloads.

The app carries its own Python and engine; nothing else is needed.

To build that disk image: `UV=$(which uv) ./macos/release.sh` (needs `uv python install 3.12`,
a Developer ID certificate and saved notary credentials; `SIGN_ID=-` builds an unsigned one
for testing).

### From source

```bash
git clone git@github.com:thebluefowl/vidgrab.git && cd vidgrab
./install.sh
```

That installs everything missing and then opens the app: mise itself (via brew, or
https://mise.run), then python + uv + ffmpeg through mise, aria2 through your system
package manager (brew/apt/dnf/pacman/zypper), then `.venv` + yt-dlp. Re-runnable — it
only fills gaps. `./install.sh --no-run` to set up without launching.

Afterwards:

```bash
mise run app        # the macOS app (built on first run)
./run.sh            # same, re-running install.sh if something is missing
mise run get -- URL # command line
mise run update     # refresh yt-dlp extractors
```

`mise.toml` pins the toolchain and every task (`app`, `get`, `formats`, `doctor`,
`bundle`, `update`) creates `.venv` on first use. Without mise, `./vidgrab.sh <cmd>` bootstraps a
plain venv — but then ffmpeg is on you.

### Why ffmpeg matters

Adaptive streams (DASH, and most HLS above 720p) are **multi-file variants**: video and
audio arrive as separate tracks that have to be muxed into one file. ffmpeg does that
mux, plus audio conversion, container remuxing and subtitle embedding.

Without it, VidGrab downgrades your request to a single already-muxed file
(`best[ext=mp4]/best` and friends) rather than handing you a silent video, and disables
the post-processors. Presets get downgraded; a raw `-f` selector or explicit format id
is passed through untouched, since you asked for something specific.

## The app

```bash
mise run app                 # build on first run, then open it
mise run bundle              # build macos/build/VidGrab.app
./make-app.sh --install      # build it and copy to /Applications
```

A SwiftUI app in `macos/` (macOS 15+, Apple Silicon). It talks to the engine over
loopback HTTP: if no engine is running it starts `vidgrab serve` from this checkout's
`.venv` and logs to `~/Library/Logs/vidgrab-engine.log`. Building needs only the Xcode
Command Line Tools.

Paste a link, pick a quality inside the field, **Save** (⌘S). The sliders icon next to
quality (⌘E) holds per-download choices: folder, file type, subtitles, sponsor skipping,
playlists, part of a video, live streams. A dot on it means something there is on.
The gear (⌘,) is app-wide Settings: appearance, default folder and quality, downloads at
once, notifications, resume at launch, network and sign-in, leftover pieces, the browser
extension.

### Chrome capture extension

The optional `extension/` directory contains a Manifest V3 extension that scans the
active tab for the page URL, media elements, and visible `.m3u8`/`.mpd`/media requests.
It opens the selected candidate in VidGrab and passes the page URL as its referer when
needed. Load it from `chrome://extensions` with **Developer mode → Load unpacked**.

The queue splits into what's saving now and what's finished, with live progress, speed and
time remaining. Finished jobs get **Play** and **Show file**; failed and stopped ones get
**Try again**, which resubmits the original URL and settings and resumes from the partial
file rather than starting over.

The gear in the corner holds what applies to the app rather than to one download:
appearance (auto/light/dark), the default folder and starting quality, how many downloads
run at once, clipboard watching, notifications, and whether unfinished jobs resume at
launch. Changes take effect immediately and are remembered in
`~/.local/state/vidgrab/settings.json`.

Engine failures are translated before they are shown — a 403 says to try browser cookies,
a login wall says which control to reach for, DRM says it will not be bypassed. The
original yt-dlp text stays on hover.

Ways to get a link in without typing:

- **Drag a link onto the window** from any browser.
- **Watch my clipboard** (Settings) — copy any video link and it saves itself.
- **The browser extension** — sends the page, or the stream it found, straight to VidGrab.

## Saving part of a video

```bash
mise run get -- URL --section 1:30-4:00     # just that range
mise run get -- URL --split-chapters        # one file per chapter
mise run get -- URL --layout plex           # Show/Season/Episode folders
mise run get -- URL --layout uploader       # a folder per channel
```

Cuts are forced onto real keyframes, so a `1:00-1:20` request produces exactly 20.0s
rather than starting at whatever keyframe came before. `--layout` is ignored when you
pass your own `-t/--template`.

## Live streams

```bash
mise run get -- URL --live-duration 5:00    # stop cleanly after five minutes
mise run get -- URL --live-from-start       # rewind to the start of the stream
```

A duration cap hands the transfer to ffmpeg's `-t`, which closes the container properly.
Killing a download mid-flight does not, so prefer the cap over Stop when you know how
much you want.

## Clipboard watching, without the UI

```bash
mise run watch                  # queue every video URL you copy, ctrl-c to stop
mise run watch -- -f 720p -a    # same, with any get flags applied
```

Whatever is already on the clipboard when watching starts is ignored, so it doesn't fire
on a stale link.

## CLI

```bash
mise run get -- URL...                          # best quality
mise run get -- URL -f 1080p -o ~/Movies
mise run get -- URL -a --audio-codec mp3        # audio only
mise run get -- URL --subs --embed-subs --thumb
mise run get -- PLAYLIST_URL --playlist -j 4    # 4 concurrent downloads
mise run formats -- URL                         # list every available format
mise run update                                 # upgrade yt-dlp extractors
```

`./vidgrab.sh get URL …` works the same way without mise.

Presets: `best 2160p 1440p 1080p 720p 480p smallest audio`. Anything else you pass to
`-f` goes straight through as a yt-dlp format selector or `format_id`, so
`-f 'bestvideo[vcodec^=av01]+bestaudio'` works.

### Streams behind a login

```bash
./vidgrab.sh get URL --cookies-from-browser chrome
./vidgrab.sh get URL --cookies cookies.txt --referer https://site.example/
./vidgrab.sh get URL -H 'Authorization: Bearer …'
```

This reuses *your own* session; it is not a DRM bypass.

### Bare manifest URLs

Grab the `.m3u8`/`.mpd` from DevTools → Network → filter `m3u8`, then pass it directly.
Some CDNs check `Referer` — add `--referer <page url>`.

### Speed

Defaults: 16 parallel fragments, 10MB ranged requests, 1MB socket buffer, and a 100KB/s
throttle floor that re-extracts a stalled stream instead of riding it out. `aria2c` is
used automatically for plain files when installed; HLS/DASH stay on the native
downloader. Each page is fetched once per download. Metadata embedding is off by
default, because yt-dlp does it as a second ffmpeg pass that rewrites the whole file.

```bash
mise run get -- URL -n 32                  # more parallel fragments (HLS/DASH)
mise run get -- URL --downloader aria2c    # force aria2c (-x16 -s16 -k1M)
mise run get -- URL --downloader native    # force yt-dlp's own downloader
mise run get -- URL --chunk-size 0         # one long request instead of ranged
mise run get -- URL --throttle-floor 0     # never re-extract on a slow stream
mise run get -- URL --limit-rate 2M        # cap instead
```

What actually helps depends on the source. On a 64MB fragmented HLS variant from a
well-provisioned CDN, native and aria2c measured 8.9s vs 9.5s — the link was the
bottleneck and fragments were already parallel. aria2c wins on single-file progressive
downloads and hosts that throttle one long-lived connection; `-n 16` matters more on
fragmented streams.

On a single-file download aria2c owns the whole transfer and yt-dlp emits no progress
events, so progress is polled off the growing file on disk instead. If aria2c fails
outright — some hosts ignore `Range` requests — the job retries once on the native
downloader. `--downloader native` brings back exact live progress.

### Resuming

Interrupted downloads resume; just run the same command or re-paste the URL.

- Progressive files continue from the partial `.part` file.
- Fragmented streams (HLS/DASH) keep `.part-FragNNN.part` plus a `.ytdl` index and pick
  up at the last completed fragment.
- aria2c resumes from its own `.aria2` control file.

The queue survives restarts too. It is written to
`~/.local/state/vidgrab/queue.json` (override with `VIDGRAB_STATE_DIR`) on every change,
and anything still unfinished is re-queued on launch, continuing from its partial file
rather than starting over — measured on an interrupted 1080p pull, 35MB on disk before
the restart and 173MB after, resuming at 32%. Start with `--no-resume` to leave them
alone. Jobs you stopped yourself stay stopped; save them again to pick up where they
left off.

Also: `--proxy socks5://…`, and `-j N` for concurrent downloads across URLs.

## Layout

| Path | What |
|---|---|
| `install.sh` | one-shot dependency bootstrap, mise included |
| `run.sh` | open the app |
| `make-app.sh` | build the macOS app, `--install` to copy it to /Applications |
| `macos/` | the SwiftUI app; `macos/build.sh` builds it |
| `extension/` | the browser extension (Manifest V3) |
| `packaging/` | the app icon |
| `vidgrab/core.py` | engine: probe, DRM refusal, presets, sections, layouts, downloader tuning, job manager |
| `vidgrab/server.py` | stdlib HTTP server + JSON API (`/api/probe`, `/api/download`, `/api/jobs`, `/api/retry`, …) |
| `vidgrab/settings.py` | app-level preferences behind the gear |
| `vidgrab/engine_update.py` | keeps yt-dlp (and its YouTube helper) current without pip |
| `vidgrab/singleton.py` | one engine per machine, so two copies cannot race |
| `vidgrab/state.py` | queue persistence and resume-on-launch |
| `vidgrab/clipboard.py` | clipboard watcher (pbpaste / wl-paste / xclip / xsel) |
| `vidgrab/notify.py` | desktop notifications |
| `vidgrab/cli.py` | argparse front end |

### Tests

```bash
mise run test        # pytest over the engine, settings, lock and HTTP API
```

93 tests, no network and no reliance on an installed vidgrab: every persistent
path is redirected to a tmp dir. That redirection is itself asserted, because an
earlier version of the fixture looked right and did nothing — `state.save` bound
its path as a default argument at import time, so the suite was quietly reading
and writing the real queue.

CI runs the suite on macOS and Linux, and builds the macOS app.

### Other platforms

The engine and CLI run on macOS and Linux; the app is macOS only. Windows is
untested. Elsewhere,
use `vidgrab get`, or `vidgrab serve` with the browser extension.

Install as a real command instead of the shell wrapper:

```bash
pipx install .    # then: vidgrab get URL
```

## Keeping the engine current

Sites change every week, and extractors are what breaks.

**Settings → Download engine → Check for updates**, or:

```bash
vidgrab update-engine     # no pip needed
mise run update           # updates .venv instead
```

yt-dlp is pure Python, so its wheel (and the matching yt-dlp-ejs YouTube helper) is
unpacked into a writable directory that takes precedence over the
bundled copy on `sys.path`. The download is checked against the SHA-256 PyPI
publishes and discarded on any mismatch; a failed unpack leaves the working copy
untouched. `vidgrab doctor` reports which copy is loaded — `bundled`, `updated`
or `environment`. An update applies at the next launch, because the running
process has already imported the old one.

Installed to `~/Library/Application Support/vidgrab/engine` on macOS,
`~/.local/share/vidgrab/engine` on Linux, `%LOCALAPPDATA%\vidgrab\engine` on
Windows. Override with `VIDGRAB_ENGINE_DIR`.

## Notes

- Only one engine runs at a time. The app connects to a running engine instead of
  starting a second one — two engines would share a queue and, with resume-on-launch, restart the same downloads into the same
  folder. The lock is held on an open file descriptor, so a crash releases it.
  `get`, `formats` and `watch` run their own queue and are unaffected.
- Live streams download until you hit Stop.
- Sites break constantly; updating the engine fixes most extractor failures.
- Cancelling mid-download leaves `.part` files in the output dir — **Try again** uses them.
- A host that accepts a connection and then goes quiet times out after 20s rather than
  hanging the job forever.

## Licence

The source code is MIT — see [LICENSE](LICENSE).

VidGrab is a front end for [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense) and
drives [ffmpeg](https://ffmpeg.org/) and optionally [aria2](https://aria2.github.io/),
which are separately licensed and not distributed with it.

The release app bundles Python and yt-dlp's dependencies, including mutagen
(GPL-2.0-or-later) and Apache-2.0 code, so the app as distributed is a combined work
under GPL-3.0-or-later. Every bundled component's licence is in
`VidGrab.app/Contents/Resources/THIRD-PARTY-NOTICES.txt`; `macos/release.sh` builds it
from the packages themselves and `packaging/licenses/`.
