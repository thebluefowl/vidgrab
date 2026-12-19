# vidgrab

Download streaming video from the web — progressive files, HLS (`.m3u8`), DASH (`.mpd`),
and any site yt-dlp has an extractor for. A desktop app, a browser UI and a CLI, all the
same engine.

**DRM is out of scope.** Streams encrypted with Widevine / PlayReady / FairPlay are
detected during probe and refused before anything touches disk. Only download content
you have the right to download.

## Install

```bash
git clone git@github.com:thebluefowl/vidgrab.git && cd vidgrab
./install.sh
```

That installs everything missing and then opens the UI: mise itself (via brew, or
https://mise.run), then python + uv + ffmpeg through mise, aria2 through your system
package manager (brew/apt/dnf/pacman/zypper), then `.venv` + yt-dlp. Re-runnable — it
only fills gaps. `./install.sh --no-run` to set up without launching.

Afterwards:

```bash
mise run app        # the desktop window
./run.sh            # the browser UI (re-runs install.sh if something is missing)
mise run get -- URL # command line
mise run update     # refresh yt-dlp extractors
```

`mise.toml` pins the toolchain and every task (`app`, `ui`, `get`, `formats`, `doctor`,
`bundle`, `update`) creates `.venv` on first use. Without mise, `./vidgrab.sh <cmd>` bootstraps a
plain venv — but then ffmpeg is on you.

### Why ffmpeg matters

Adaptive streams (DASH, and most HLS above 720p) are **multi-file variants**: video and
audio arrive as separate tracks that have to be muxed into one file. ffmpeg does that
mux, plus audio conversion, container remuxing and subtitle embedding.

Without it, vidgrab downgrades your request to a single already-muxed file
(`best[ext=mp4]/best` and friends) rather than handing you a silent video, and disables
the post-processors. Presets get downgraded; a raw `-f` selector or explicit format id
is passed through untouched, since you asked for something specific.

## The desktop app

```bash
mise run app                 # run it from source
mise run bundle              # build dist/vidgrab.app
./make-app.sh --install      # build it and copy to /Applications
```

The window is [pywebview](https://pywebview.flowrl.com/) around the same page the browser
UI serves: the HTTP server still runs, bound to loopback, and is started and stopped with
the window. `make-app.sh` freezes the lot with PyInstaller — Python, yt-dlp and the page
all inside a ~44MB `.app`, no venv and no terminal. ffmpeg and aria2c are still looked up
on `PATH`.

The bundled binary is still the CLI:

```bash
dist/vidgrab.app/Contents/MacOS/vidgrab get URL
```

macOS only for the bundle; the window itself works anywhere pywebview does.

## The UI

```bash
mise run app                 # native window
./run.sh                     # or a browser tab, http://127.0.0.1:8719
```

Paste a link, pick a quality, **Save video** (or ⌘/Ctrl+Enter). Everything else is folded
away: everyday extras (audio only, subtitles, trim, folder organization, playlists,
clipboard watching) under **More options**, and sign-in cookies, proxy, transfer method
and filename patterns under **Advanced**. **Check link** shows what a page actually
offers, and clicking a row in that table pins that exact version.

### Chrome capture extension

The optional `extension/` directory contains a Manifest V3 extension that scans the
active tab for the page URL, media elements, and visible `.m3u8`/`.mpd`/media requests.
It opens the selected candidate in vidgrab and passes the page URL as its referer when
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
- **Watch my clipboard** (More options) — copy any video link and it saves itself.
- **`?url=`** — `http://127.0.0.1:8719/?url=<encoded>&auto=1` queues immediately, for any
  Shortcut or share-sheet you want to point at it. Browser UI only.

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
downloader. Each page is fetched once per download, and a **Check link** result is
reused by the **Save** that follows (for up to 5 minutes). Metadata embedding is off by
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
| `run.sh` | open the browser UI |
| `make-app.sh` | freeze `dist/vidgrab.app` with PyInstaller |
| `vidgrab.spec` | PyInstaller recipe (bundles yt-dlp, pywebview and `web/`) |
| `packaging/` | frozen entry point and the app icon |
| `vidgrab/core.py` | engine: probe, DRM refusal, presets, sections, layouts, downloader tuning, job manager |
| `vidgrab/server.py` | stdlib HTTP server + JSON API (`/api/probe`, `/api/download`, `/api/jobs`, `/api/retry`, …) |
| `vidgrab/desktop.py` | the pywebview window and its native folder picker |
| `vidgrab/settings.py` | app-level preferences behind the gear |
| `vidgrab/engine_update.py` | keeps yt-dlp current inside a frozen bundle |
| `vidgrab/singleton.py` | one engine per machine, so two copies cannot race |
| `vidgrab/state.py` | queue persistence and resume-on-launch |
| `vidgrab/clipboard.py` | clipboard watcher (pbpaste / wl-paste / xclip / xsel) |
| `vidgrab/notify.py` | desktop notifications |
| `vidgrab/cli.py` | argparse front end |
| `frontend/` | the UI: Vue 3 + TypeScript + Vite |
| `vidgrab/web/` | **build output** — what the server serves and PyInstaller embeds. Not source; run `mise run ui:build` |

### Tests

```bash
mise run test        # pytest over the engine, settings, lock and HTTP API
```

93 tests, no network and no reliance on an installed vidgrab: every persistent
path is redirected to a tmp dir. That redirection is itself asserted, because an
earlier version of the fixture looked right and did nothing — `state.save` bound
its path as a default argument at import time, so the suite was quietly reading
and writing the real queue.

CI runs the suite on macOS, Linux and Windows. That matrix is the only place the
platform-specific code — the instance lock, the engine directory, the clipboard
readers — gets exercised on anything but the developer's own machine.

### Other platforms

The engine, CLI and window are cross-platform; only the bundling is not.
`make-app.sh` is macOS-only, since it renders the icon with `sips`/`iconutil`
and produces a `.app`. Elsewhere:

```bash
mise run ui:build
pyinstaller vidgrab.spec        # dist/vidgrab/ with the executable inside
```

PyInstaller treats `BUNDLE` as a no-op off macOS, so the same spec works
everywhere. Windows builds as a console app so the CLI subcommands can still
print; macOS is windowed, and its inner binary prints anyway when run from a
terminal. Windows has no icon yet — there is no `.ico` in `packaging/`.

### Working on the UI

```bash
mise run ui:dev      # Vite with hot reload on :5273, API proxied to a running vidgrab
mise run ui:build    # one-off production build into vidgrab/web
```

`ui:dev` proxies `/api` to `http://127.0.0.1:8719`, so start `mise run ui` (or the app) in
another terminal first. Point it elsewhere with `VIDGRAB_API`.

The palette and every shared class live in `frontend/src/styles.css` as plain global CSS
rather than scoped blocks — the class names are shared across components and the colours
are the app's identity.

Install as a real command instead of the shell wrapper:

```bash
mise run ui:build && pipx install .    # then: vidgrab app
```

## Keeping the engine current

Sites change every week, and extractors are what breaks. The `.app` bundles
yt-dlp, so a bundle built today would slowly stop working with no way to fix it
short of reinstalling.

**Settings → Download engine → Check for updates**, or:

```bash
vidgrab update-engine     # works inside the bundle, where there is no pip
mise run update           # from source, updates .venv instead
```

There is no pip in a frozen bundle and none is needed: yt-dlp is pure Python, so
its wheel is unpacked into a writable directory that takes precedence over the
bundled copy on `sys.path`. The download is checked against the SHA-256 PyPI
publishes and discarded on any mismatch; a failed unpack leaves the working copy
untouched. `vidgrab doctor` reports which copy is loaded — `bundled`, `updated`
or `environment`. An update applies at the next launch, because the running
process has already imported the old one.

Installed to `~/Library/Application Support/vidgrab/engine` on macOS,
`~/.local/share/vidgrab/engine` on Linux, `%LOCALAPPDATA%\vidgrab\engine` on
Windows. Override with `VIDGRAB_ENGINE_DIR`.

## Notes

- Only one engine runs at a time. Launching the app again raises the window that
  is already open instead of starting a second one — two engines would share a
  queue and, with resume-on-launch, restart the same downloads into the same
  folder. The lock is held on an open file descriptor, so a crash releases it.
  `get`, `formats` and `watch` run their own queue and are unaffected.
- Live streams download until you hit Stop.
- Sites break constantly; updating the engine fixes most extractor failures.
- Cancelling mid-download leaves `.part` files in the output dir — **Try again** uses them.
- A host that accepts a connection and then goes quiet times out after 20s rather than
  hanging the job forever.

## Licence

MIT — see [LICENSE](LICENSE).

vidgrab is a front end for [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense) and
drives [ffmpeg](https://ffmpeg.org/) and optionally [aria2](https://aria2.github.io/),
which are separately licensed and not distributed with it. The desktop window uses
[pywebview](https://pywebview.flowrl.com/) (BSD-3-Clause), and `make-app.sh` freezes with
[PyInstaller](https://pyinstaller.org/), whose bootloader carries a GPL exception
permitting the bundling of software under any licence.
