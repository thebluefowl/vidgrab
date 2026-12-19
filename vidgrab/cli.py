"""Command line front end."""

from __future__ import annotations

import argparse
import sys
import time

from . import core


def _fmt_size(n: float | None) -> str:
    if not n:
        return "?"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}PB"


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("-f", "--format", default="best",
                   help="preset (%s) or raw yt-dlp selector/format_id" % "|".join(core.PRESETS))
    p.add_argument("-o", "--out", default=core.DEFAULT_DIR, help="output directory")
    p.add_argument("-t", "--template", default=core.Options.template, help="yt-dlp output template")
    p.add_argument("-a", "--audio", action="store_true", help="extract audio only")
    p.add_argument("--audio-codec", default="mp3", help="mp3|m4a|opus|flac|wav")
    p.add_argument("--remux", default="", help="remux container, e.g. mp4/mkv")
    p.add_argument("--subs", action="store_true", help="download subtitles")
    p.add_argument("--sub-langs", default="en.*")
    p.add_argument("--embed-subs", action="store_true")
    p.add_argument("--thumb", action="store_true", help="embed thumbnail")
    p.add_argument("--sponsorblock", action="store_true", help="strip sponsor segments")
    p.add_argument("--playlist", action="store_true", help="grab whole playlist/channel")
    p.add_argument("--section", default="", metavar="START-END",
                   help="download only this range, e.g. 1:30-4:00")
    p.add_argument("--split-chapters", action="store_true", help="one file per chapter")
    p.add_argument("--layout", default="flat", choices=tuple(core.LAYOUTS),
                   help="output folder layout (ignored if -t/--template is given)")
    p.add_argument("--live-duration", default="", metavar="SECS",
                   help="stop a live capture after this long, e.g. 300 or 5:00")
    p.add_argument("--live-from-start", action="store_true",
                   help="capture a live stream from its beginning")
    p.add_argument("-n", "--connections", type=int, default=16, help="parallel fragment downloads")
    p.add_argument("--downloader", default="auto", choices=("native", "aria2c", "auto"),
                   help="auto uses aria2c for plain files when installed and native for "
                        "HLS/DASH; aria2c reports no progress (it is polled off disk instead)")
    p.add_argument("--chunk-size", default="10M", help="ranged-request size, 0 to disable")
    p.add_argument("--buffer-size", default="1M", help="socket read size")
    p.add_argument("--throttle-floor", default="100K",
                   help="re-extract when speed drops below this, 0 to disable")
    p.add_argument("--limit-rate", default="", help="e.g. 2M or 500K")
    p.add_argument("--proxy", default="")
    p.add_argument("--referer", default="")
    p.add_argument("--user-agent", default="")
    p.add_argument("--cookies-from-browser", default="",
                   help="chrome|safari|firefox|edge|brave|chromium|opera|vivaldi")
    p.add_argument("--cookies", default="", help="path to a Netscape cookies.txt")
    p.add_argument("-H", "--header", action="append", default=[], metavar="K:V",
                   help="extra HTTP header (repeatable)")


def _parse_rate(s: str) -> int:
    if not s:
        return 0
    s = s.strip().upper()
    mult = {"K": 1024, "M": 1024**2, "G": 1024**3}.get(s[-1], 1)
    return int(float(s[:-1] if mult > 1 else s) * mult)


def _options(a: argparse.Namespace) -> core.Options:
    headers = {}
    for h in a.header:
        if ":" in h:
            k, v = h.split(":", 1)
            headers[k.strip()] = v.strip()
    return core.Options(
        fmt=a.format, out_dir=a.out, template=a.template, playlist=a.playlist,
        audio_only=a.audio, audio_codec=a.audio_codec, remux=a.remux,
        subtitles=a.subs, sub_langs=a.sub_langs, embed_subs=a.embed_subs,
        thumbnail=a.thumb, sponsorblock=a.sponsorblock, connections=a.connections,
        section=a.section, split_chapters=a.split_chapters, layout=a.layout,
        live_duration=int(core.parse_timestamp(a.live_duration)) if a.live_duration else 0,
        live_from_start=a.live_from_start,
        downloader=a.downloader, buffer_size=_parse_rate(a.buffer_size) or 1 << 20,
        chunk_size=_parse_rate(a.chunk_size), throttle_floor=_parse_rate(a.throttle_floor),
        rate_limit=_parse_rate(a.limit_rate), proxy=a.proxy, referer=a.referer,
        user_agent=a.user_agent, cookies_from_browser=a.cookies_from_browser,
        cookie_file=a.cookies, headers=headers,
    )


def cmd_get(a: argparse.Namespace) -> int:
    o = _options(a)
    if not core.have_ffmpeg():
        print("[!] ffmpeg not found — falling back to single-file formats "
              "(no video+audio merge, no audio conversion). brew install ffmpeg", file=sys.stderr)
    mgr = core.Manager(workers=a.jobs)
    jobs = [mgr.submit(u, o) for u in a.urls]
    last = ""
    while any(j.status not in ("done", "error", "cancelled") for j in jobs):
        active = [j for j in jobs if j.status in ("probing", "downloading", "processing")]
        line = " | ".join(
            f"{(j.title or j.url)[:34]} {j.percent:5.1f}% {_fmt_size(j.speed)}/s" for j in active[:3]
        ) or "waiting"
        done = sum(1 for j in jobs if j.status == "done")
        line = f"[{done}/{len(jobs)}] {line}"
        if line != last:
            print("\r\033[K" + line[:160], end="", flush=True)
            last = line
        time.sleep(0.3)
    print("\r\033[K", end="")
    rc = 0
    for j in jobs:
        if j.status == "done":
            print(f"ok      {j.filename or j.title}")
        else:
            rc = 1
            print(f"{j.status:<7} {j.title or j.url}: {j.error}", file=sys.stderr)
    return rc


def cmd_formats(a: argparse.Namespace) -> int:
    info = core.probe(a.url, _options(a))
    if info["kind"] == "playlist":
        print(f"playlist: {info['title']} ({info['count']} items)")
        for i, e in enumerate(info["entries"], 1):
            print(f"{i:4}. {e['title']}  {e['url']}")
        return 0
    print(f"{info['title']}  [{info['extractor']}]  {info.get('duration') or '?'}s")
    print(f"{'id':<16}{'ext':<6}{'res':<11}{'fps':<5}{'size':<9}{'proto':<10}codec")
    for f in info["formats"]:
        res = f"{f['width']}x{f['height']}" if f.get("height") else ("audio" if f.get("acodec") not in (None, "none") else "-")
        codec = f"{(f.get('vcodec') or '-').split('.')[0]}/{(f.get('acodec') or '-').split('.')[0]}"
        print(f"{str(f['format_id']):<16}{str(f['ext']):<6}{res:<11}"
              f"{str(f.get('fps') or '-'):<5}{_fmt_size(f.get('filesize')):<9}"
              f"{str(f.get('protocol') or '-'):<10}{codec}")
    return 0


# The flags are overrides: None means "whatever the saved settings say".
def _override(flag: bool, value: bool) -> bool | None:
    return value if flag else None


def cmd_ui(a: argparse.Namespace) -> int:
    from .server import serve
    serve(a.host, a.port, not a.no_browser,
          resume=_override(a.no_resume, False), watch=_override(a.watch, True))
    return 0


def cmd_serve(a: argparse.Namespace) -> int:
    """The engine alone: native front ends talk to it over HTTP."""
    from .server import serve
    serve(a.host, a.port, False, resume=_override(a.no_resume, False), watch=_override(a.watch, True))
    return 0


def cmd_update_engine(a: argparse.Namespace) -> int:
    """Refresh yt-dlp itself. The bundled app cannot pip-install, so this
    unpacks the wheel into a writable directory that wins on sys.path."""
    from . import engine_update

    st = engine_update.status()
    print(f"current     yt-dlp {st['version'] or '?'} ({st['source']})")
    try:
        result = engine_update.update()
    except Exception as e:  # noqa: BLE001 - one clean line, whatever went wrong
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(result["message"])
    if result["updated"]:
        print(f"installed to {engine_update.engine_dir()}")
    return 0


def cmd_app(a: argparse.Namespace) -> int:
    from .desktop import run
    return run(resume=_override(a.no_resume, False), watch=_override(a.watch, True),
               debug=a.debug)


def cmd_watch(a: argparse.Namespace) -> int:
    """Queue every URL copied to the clipboard until interrupted."""
    from . import clipboard
    if not clipboard.available():
        print("no clipboard tool found (need pbpaste, wl-paste, xclip or xsel)", file=sys.stderr)
        return 1
    o = _options(a)
    mgr = core.Manager(workers=a.jobs)
    print("watching clipboard — copy a video URL to queue it, ctrl-c to stop")

    def queue(url: str) -> None:
        print(f"+ {url}")
        mgr.submit(url, o)

    watcher = clipboard.Watcher(queue)
    watcher.start()
    try:
        while True:
            time.sleep(0.5)
            for j in list(mgr.jobs.values()):
                if j.status in ("done", "error") and not getattr(j, "_reported", False):
                    j._reported = True  # type: ignore[attr-defined]
                    print(f"{'ok' if j.status == 'done' else j.status}      "
                          f"{j.filename or j.title}{(': ' + j.error) if j.error else ''}")
    except KeyboardInterrupt:
        watcher.stop()
        active = [j for j in mgr.jobs.values()
                  if j.status in ("queued", "probing", "downloading", "processing")]
        if active:
            print(f"\n{len(active)} job(s) still running — waiting, ctrl-c again to abandon")
            try:
                while any(j.status in ("queued", "probing", "downloading", "processing")
                          for j in mgr.jobs.values()):
                    time.sleep(0.5)
            except KeyboardInterrupt:
                pass
        print("\nstopped watching")
    return 0


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    # macOS hands a process serial number to bundled apps launched from Finder,
    # which argparse would reject.
    argv = [x for x in argv if not x.startswith("-psn_")]
    # Double-clicking the .app runs the same binary with no arguments, and the
    # only sensible thing to do then is open the window.
    if not argv and getattr(sys, "frozen", False):
        argv = ["app"]

    ap = argparse.ArgumentParser(
        prog="vidgrab",
        description="Download streaming video (HLS/DASH/progressive) from the web. "
                    "DRM-protected streams are refused.",
    )
    sub = ap.add_subparsers(dest="cmd")

    g = sub.add_parser("get", help="download one or more URLs")
    g.add_argument("urls", nargs="+")
    g.add_argument("-j", "--jobs", type=int, default=3, help="concurrent downloads")
    _add_common(g)
    g.set_defaults(func=cmd_get)

    f = sub.add_parser("formats", help="list available formats for a URL")
    f.add_argument("url")
    _add_common(f)
    f.set_defaults(func=cmd_formats)

    d = sub.add_parser("app", help="open the desktop window (default when double-clicked)")
    d.add_argument("--no-resume", action="store_true",
                   help="do not re-queue unfinished jobs from the saved queue")
    d.add_argument("--watch", action="store_true", help="watch the clipboard on startup")
    d.add_argument("--debug", action="store_true", help="open the web inspector")
    d.set_defaults(func=cmd_app)

    u = sub.add_parser("ui", help="start the local web UI in a browser")
    u.add_argument("--host", default="127.0.0.1")
    u.add_argument("-p", "--port", type=int, default=8719)
    u.add_argument("--no-browser", action="store_true")
    u.add_argument("--no-resume", action="store_true",
                   help="do not re-queue unfinished jobs from the saved queue")
    u.add_argument("--watch", action="store_true", help="watch the clipboard on startup")
    u.set_defaults(func=cmd_ui)

    sv = sub.add_parser("serve", help="run the engine headless (no window, no browser)")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("-p", "--port", type=int, default=8719)
    sv.add_argument("--no-resume", action="store_true",
                    help="do not re-queue unfinished jobs from the saved queue")
    sv.add_argument("--watch", action="store_true", help="watch the clipboard on startup")
    sv.set_defaults(func=cmd_serve)

    w = sub.add_parser("watch", help="queue every video URL you copy")
    w.add_argument("-j", "--jobs", type=int, default=3, help="concurrent downloads")
    _add_common(w)
    w.set_defaults(func=cmd_watch)

    sub.add_parser(
        "update-engine",
        help="update yt-dlp itself (works inside the bundled app, where pip is absent)",
    ).set_defaults(func=cmd_update_engine)

    sub.add_parser("doctor", help="show engine versions and paths").set_defaults(
        func=lambda a: (print("\n".join(f"{k:<16}{v}" for k, v in core.engine_info().items())), 0)[1]
    )

    a = ap.parse_args(argv)
    if not getattr(a, "func", None):
        ap.print_help()
        return 2
    try:
        return a.func(a)
    except core.DrmProtected as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("\naborted", file=sys.stderr)
        return 130
    except Exception as e:  # noqa: BLE001
        print(f"error: {core._clean(str(e))}", file=sys.stderr)
        return 1
