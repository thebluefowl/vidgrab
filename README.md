# vidgrab

Download streaming video from the web — progressive files, HLS (`.m3u8`), DASH (`.mpd`),
and any site yt-dlp has an extractor for. Local web UI + CLI, one dependency.

**DRM is out of scope.** Streams encrypted with Widevine / PlayReady / FairPlay are
detected during probe and refused before anything touches disk. Only download content
you have the right to download.

## Install

```bash
git clone git@github.com:thebluefowl/vidgrab.git && cd vidgrab
./vidgrab.sh doctor          # bootstraps .venv + yt-dlp on first run
brew install ffmpeg          # optional but recommended (see below)
```

Without ffmpeg, vidgrab silently falls back to single-file formats — no video+audio
merge, no audio conversion, no subtitle embedding. Quality caps out at whatever the
site serves as one muxed file.

## Web UI

```bash
./vidgrab.sh ui              # http://127.0.0.1:8719 , opens your browser
```

Paste URLs (one per line) → **Inspect** to see the format table → click a row to pin an
exact format, or leave it on a quality preset → **Download**. The queue shows live
percent, speed, ETA, and a Stop button per job; **Show** reveals the finished file in
Finder. Binds to loopback only.

## CLI

```bash
./vidgrab.sh get URL...                          # best quality
./vidgrab.sh get URL -f 1080p -o ~/Movies
./vidgrab.sh get URL -a --audio-codec mp3        # audio only
./vidgrab.sh get URL --subs --embed-subs --thumb
./vidgrab.sh get PLAYLIST_URL --playlist -j 4    # 4 concurrent downloads
./vidgrab.sh formats URL                         # list every available format
./vidgrab.sh update                              # upgrade yt-dlp extractors
```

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

### Throttling / networking

`--limit-rate 2M`, `-n/--connections 8` (parallel fragments), `--proxy socks5://…`.

## Layout

| Path | What |
|---|---|
| `vidgrab/core.py` | engine: probe, DRM refusal, format presets, threaded job manager |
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
