# vidgrab

Download streaming video from the web — progressive files, HLS (`.m3u8`), DASH (`.mpd`),
and any site yt-dlp has an extractor for. Local web UI + CLI, one dependency.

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
./run.sh            # open the UI (re-runs install.sh if something is missing)
mise run get -- URL # command line
mise run update     # refresh yt-dlp extractors
```

`mise.toml` pins the toolchain and every task (`ui`, `get`, `formats`, `doctor`,
`update`) creates `.venv` on first use. Without mise, `./vidgrab.sh <cmd>` bootstraps a
plain venv — but then ffmpeg is on you.

### Why ffmpeg matters

Adaptive streams (DASH, and most HLS above 720p) are **multi-file variants**: video and
audio arrive as separate tracks that have to be muxed into one file. ffmpeg does that
mux, plus audio conversion, container remuxing and subtitle embedding.

Without it, vidgrab downgrades your request to a single already-muxed file
(`best[ext=mp4]/best` and friends) rather than handing you a silent video, and disables
the post-processors. Presets get downgraded; a raw `-f` selector or explicit format id
is passed through untouched, since you asked for something specific.

## Web UI

```bash
./run.sh                     # http://127.0.0.1:8719 , opens your browser
```

Paste URLs (one per line) → **Inspect** to see the format table → click a row to pin an
exact format, or leave it on a quality preset → **Download**. The queue shows live
percent, speed, ETA, and a Stop button per job; **Show** reveals the finished file in
Finder. Binds to loopback only.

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

Defaults: 8 parallel fragments, 10MB ranged requests, 1MB socket buffer, and a 100KB/s
throttle floor that re-extracts a stalled stream instead of riding it out. `aria2c` is
used automatically when installed.

```bash
mise run get -- URL -n 16                  # more parallel fragments (HLS/DASH)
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

**native is the default on purpose.** On a single-file download aria2c owns the whole
transfer and yt-dlp emits no progress events, so the UI would sit at "downloading 0%"
until the file landed. With aria2c selected, progress is polled off the growing file on
disk instead, and if aria2c fails outright — some hosts ignore `Range` requests — the
job retries once on the native downloader.

### Resuming

Interrupted downloads resume; just run the same command or re-paste the URL.

- Progressive files continue from the partial `.part` file.
- Fragmented streams (HLS/DASH) keep `.part-FragNNN.part` plus a `.ytdl` index and pick
  up at the last completed fragment.
- aria2c resumes from its own `.aria2` control file.

The queue itself is in memory: restarting the server clears the job list, but the
partial files survive, so re-submitting continues rather than starting over. Same for a
job you stopped with **Stop**.

Also: `--proxy socks5://…`, and `-j N` for concurrent downloads across URLs.

## Layout

| Path | What |
|---|---|
| `install.sh` | one-shot dependency bootstrap, mise included |
| `run.sh` | open the UI |
| `vidgrab/core.py` | engine: probe, DRM refusal, format presets, downloader tuning, threaded job manager |
| `vidgrab/server.py` | stdlib HTTP server + JSON API (`/api/probe`, `/api/download`, `/api/jobs`, …) |
| `vidgrab/cli.py` | argparse front end |
| `web/index.html` | single-file UI, no build step |

Install as a real command instead of the shell wrapper:

```bash
pipx install .    # then: vidgrab ui
```

## Notes

- Live streams download until you hit Stop.
- Sites break constantly; `./vidgrab.sh update` fixes most extractor failures.
- Cancelling mid-download leaves `.part` files in the output dir.
