"""Download engine: thin, opinionated wrapper around yt-dlp.

Handles progressive files (mp4/webm), adaptive streams (HLS .m3u8, DASH .mpd),
and any of the sites yt-dlp has an extractor for. DRM-protected streams are
detected and refused rather than half-downloaded.
"""

from __future__ import annotations

import itertools
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field, replace
from typing import Any

import yt_dlp
from yt_dlp.utils import DownloadError

DEFAULT_DIR = os.path.expanduser("~/Downloads/vidgrab")

# Format presets. Height caps fall back to the best available below the cap.
PRESETS: dict[str, str] = {
    "best": "bestvideo*+bestaudio/best",
    "2160p": "bestvideo[height<=2160]+bestaudio/best[height<=2160]/best",
    "1440p": "bestvideo[height<=1440]+bestaudio/best[height<=1440]/best",
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]/best",
    "smallest": "worstvideo*+worstaudio/worst",
    "audio": "bestaudio/best",
}

# Muxing separate video+audio tracks needs ffmpeg. Without it we must ask for a
# single already-muxed file, or we'd hand back a silent video (or worse, an
# audio-only file, since the "+" arm of a preset ends in bestaudio).
SINGLE_FILE_PRESETS: dict[str, str] = {
    "best": "best[ext=mp4]/best",
    "2160p": "best[height<=2160][ext=mp4]/best[height<=2160]/best",
    "1440p": "best[height<=1440][ext=mp4]/best[height<=1440]/best",
    "1080p": "best[height<=1080][ext=mp4]/best[height<=1080]/best",
    "720p": "best[height<=720][ext=mp4]/best[height<=720]/best",
    "480p": "best[height<=480][ext=mp4]/best[height<=480]/best",
    "smallest": "worst[ext=mp4]/worst",
    "audio": "bestaudio[ext=m4a]/bestaudio/best",
}


class DrmProtected(Exception):
    """Raised when a stream is encrypted with a DRM system we do not touch."""


class Cancelled(Exception):
    pass


def _widen_path() -> None:
    """An app opened from Finder gets PATH=/usr/bin:/bin, which hides Homebrew's and
    mise's ffmpeg, aria2c and node. Append the usual install places once."""
    # shortcut: newest-named version per tool; upgrade if mise naming changes.
    installs = os.path.expanduser("~/.local/share/mise/installs")
    mise = []
    for tool in ("ffmpeg", "node", "aria2", "deno", "bun"):
        versions = sorted(glob.glob(os.path.join(installs, tool, "*", "bin")))
        mise += [d for d in versions[-1:] if os.path.isdir(d)]
    parts = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d not in mise]
    # mise's real installs go first: its shims, often on PATH, fail without a trusted config.
    extra = [d for d in ("/opt/homebrew/bin", "/usr/local/bin") if os.path.isdir(d) and d not in parts]
    # Last: ffmpeg/deno the app fetched itself (tools.py), only where the user has none.
    from .tools import tools_dir

    if tools_dir() not in parts:
        extra.append(tools_dir())
    os.environ["PATH"] = os.pathsep.join(mise + parts + extra)


_widen_path()


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def have_aria2() -> bool:
    return shutil.which("aria2c") is not None


# aria2c opens its own connections per file, so it beats the native downloader on
# progressive files by a wide margin. -x/-s = connections per download, -k = split
# size, file-allocation=none avoids stalling on a big preallocate.
ARIA2_ARGS = [
    "-x16", "-s16", "-k1M", "--file-allocation=none", "--console-log-level=warn",
    "--summary-interval=0", "--min-split-size=1M", "--max-tries=10",
    "--retry-wait=2", "--timeout=20", "--http-accept-gzip=true",
    "--continue=true",  # resume from aria2's .aria2 control file
    f"--stop-with-process={os.getpid()}",  # never outlive the engine, or two copies race on one file
]


# Which job the current worker thread is downloading, so its child processes can be stopped.
_WORKER = threading.local()


class _TrackedPopen(yt_dlp.utils.Popen):
    """yt-dlp's Popen, remembered on the job so Stop can kill aria2c at once."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        job = getattr(_WORKER, "job", None)
        if job is not None:
            job._procs.append(self)
            if job._cancel.is_set():
                self.kill()


import yt_dlp.downloader.external as _external  # noqa: E402
_external.Popen = _TrackedPopen


def external_active(o: "Options") -> bool:
    return o.downloader == "aria2c" or (o.downloader == "auto" and have_aria2())


def _base_opts(o: "Options") -> dict[str, Any]:
    opts: dict[str, Any] = {
        # YouTube needs a JS runtime to unlock its formats; yt-dlp only tries deno unless told.
        "js_runtimes": {"deno": {}, "node": {}, "bun": {}},
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": not o.playlist,
        "ignoreerrors": False,
        "retries": 10,
        "fragment_retries": 20,
        # Without this a host that accepts the connection and then says nothing
        # hangs the job forever, with no progress and no error to show.
        "socket_timeout": 20,
        "concurrent_fragment_downloads": o.connections,
        "restrictfilenames": False,
        "windowsfilenames": False,
        "http_headers": dict(o.headers) if o.headers else {},
        # Bigger socket reads mean fewer syscalls on fast links.
        "buffersize": o.buffer_size,
        # Hosts that throttle a single long-lived request usually don't throttle
        # a sequence of ranged requests. 0 disables chunking.
        "http_chunk_size": o.chunk_size or None,
        # If a stream crawls below this, re-extract instead of riding it out.
        "throttledratelimit": o.throttle_floor or None,
    }
    if external_active(o):
        # "auto" hands aria2c only plain files, where its 16 connections win;
        # HLS/DASH fragments are already parallel in the native downloader.
        opts["external_downloader"] = (
            {"default": "aria2c"} if o.downloader == "aria2c" else {"http": "aria2c"}
        )
        opts["external_downloader_args"] = {"aria2c": list(ARIA2_ARGS)}
        # aria2c manages its own parallelism; yt-dlp's fragment pool would fight it.
        opts.pop("http_chunk_size", None)
    if o.cookies_from_browser:
        # yt-dlp wants a tuple: (browser, profile, keyring, container)
        opts["cookiesfrombrowser"] = (o.cookies_from_browser, None, None, None)
    if o.cookie_file:
        opts["cookiefile"] = o.cookie_file
    if o.referer:
        opts["http_headers"]["Referer"] = o.referer
    if o.user_agent:
        opts["http_headers"]["User-Agent"] = o.user_agent
    if o.proxy:
        opts["proxy"] = o.proxy
    if o.rate_limit:
        opts["ratelimit"] = o.rate_limit
        # A cap the user chose is not the site throttling: split across parallel
        # pieces it can fall below the floor and abort the download.
        opts["throttledratelimit"] = None
    return opts


@dataclass
class Options:
    """Everything a caller can vary per download."""

    fmt: str = "best"  # preset name or a raw yt-dlp format selector / format_id
    out_dir: str = DEFAULT_DIR
    template: str = "%(title)s [%(id)s].%(ext)s"
    playlist: bool = False
    audio_only: bool = False
    audio_codec: str = "mp3"
    remux: str = ""  # e.g. "mp4" — container change without re-encode
    subtitles: bool = False
    sub_langs: str = "en.*"
    embed_subs: bool = False
    thumbnail: bool = False
    # Off by default: yt-dlp embeds it in a second ffmpeg pass that rewrites the whole file.
    metadata: bool = False
    sponsorblock: bool = False
    section: str = ""  # "1:30-4:00" — fetch only this range
    split_chapters: bool = False  # one file per chapter
    layout: str = "flat"  # flat | uploader | plex — picks an output template
    live_duration: int = 0  # seconds to capture from a live stream, 0 = until stopped
    live_from_start: bool = False
    connections: int = 16  # parallel fragments (HLS/DASH) — native downloader only
    # auto: aria2c for plain files when installed (yt-dlp then reports no progress,
    # so it is polled off the growing file), native for HLS/DASH.
    downloader: str = "auto"  # native | aria2c | auto
    buffer_size: int = 1 << 20  # socket read size
    chunk_size: int = 10 << 20  # ranged-request size, 0 = one long request
    throttle_floor: int = 100 << 10  # re-extract if speed drops below this, 0 = off
    rate_limit: int = 0  # bytes/sec, 0 = unlimited
    proxy: str = ""
    referer: str = ""
    user_agent: str = ""
    cookies_from_browser: str = ""  # chrome | safari | firefox | edge | brave ...
    cookie_file: str = ""
    headers: dict[str, str] = field(default_factory=dict)

    def selector(self) -> str:
        if self.audio_only:
            return PRESETS["audio"]
        return PRESETS.get(self.fmt, self.fmt or PRESETS["best"])


# ---------------------------------------------------------------- DRM / probe


def _fmt_has_drm(f: dict) -> bool:
    if f.get("has_drm"):
        return True
    # HLS/DASH manifests surface encryption in these fields.
    if f.get("_drm") or f.get("drm"):
        return True
    return False


def assert_no_drm(info: dict) -> None:
    if info.get("_has_drm"):
        raise DrmProtected("stream is DRM-protected (Widevine/PlayReady/FairPlay)")
    formats = info.get("formats") or []
    if formats and all(_fmt_has_drm(f) for f in formats):
        raise DrmProtected("every available format is DRM-protected")


# "Check link" results, kept briefly so the Save that follows does not fetch the
# page again. Short-lived because the media URLs inside them expire.
INFO_TTL = 300.0
_INFO: dict[tuple[str, str], tuple[float, dict]] = {}
_INFO_LOCK = threading.Lock()


def _info_key(url: str, o: Options) -> tuple[str, str]:
    # Pinning a format after a check must still hit: fmt only matters at download.
    d = asdict(o)
    d.pop("fmt")
    return url, json.dumps(d, sort_keys=True)


def extract(url: str, o: Options) -> dict:
    """Fetch metadata + formats once, without downloading. Raw yt-dlp info."""
    opts = build_opts(o)
    opts["skip_download"] = True
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        # Cloudflare's bot check: yt-dlp itself says to retry as a real browser.
        # Off by default because it is slower; on only when the site demands it.
        if "impersonate" not in str(e):
            raise
    opts["extractor_args"] = {**opts.get("extractor_args", {}), "generic": {"impersonate": [""]}}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def _remember(url: str, o: Options, info: dict) -> None:
    now = time.time()
    with _INFO_LOCK:
        for k in [k for k, (t, _) in _INFO.items() if now - t > INFO_TTL]:
            del _INFO[k]
        _INFO[_info_key(url, o)] = (now, info)


def _cached_or_extract(url: str, o: Options) -> dict:
    with _INFO_LOCK:
        hit = _INFO.pop(_info_key(url, o), None)
    if hit and time.time() - hit[0] < INFO_TTL:
        return hit[1]
    return extract(url, o)


def _download_info(info: dict, o: Options, hooks: list | None = None) -> None:
    """Download from already-extracted info, as yt-dlp's --load-info-json does."""
    opts = build_opts(o, hooks)
    # The throttle floor is checked per piece; on a segmented-only stream (HLS/DASH)
    # sixteen parallel pieces each fall under it and the whole download aborts.
    if _segmented_only(info):
        opts["throttledratelimit"] = None
    _fix_script_ext(info)
    with yt_dlp.YoutubeDL(opts) as ydl:
        if info.get("_type") in ("playlist", "multi_video"):
            # sanitize_info drops "entries", so a playlist is fetched again and downloaded whole.
            ydl.download([info.get("original_url") or info["webpage_url"]])
            return
        ydl.process_ie_result(ydl.sanitize_info(info, True), download=True)


try:
    from yt_dlp.utils._utils import _UnsafeExtensionError

    _SAFE_EXTS = frozenset(_UnsafeExtensionError.ALLOWED_EXTENSIONS)
except (ImportError, AttributeError):  # private in yt-dlp; fall back to the common ones
    _SAFE_EXTS = frozenset({"mp4", "m4a", "webm", "mkv", "mov", "flv", "ts", "mp3", "ogg", "m3u8", "mpd"})


def _name_direct(info: dict, title: str, url: str = "") -> None:
    """A bare file or stream link has no real title or id: yt-dlp uses the URL's last
    path part ("master", "index", or a 300-char query string). Use the page title the
    extension sent and a short id from the URL, so two streams never share a file name
    (yt-dlp would call the second one "already downloaded" and save nothing)."""
    if title and title != info.get("webpage_url") and title != url:
        info["title"] = title
    vid = str(info.get("id") or "")
    if url or len(vid) > 40 or "?" in vid:
        key = url.split("?", 1)[0] if url else vid
        info["id"] = hashlib.sha1(key.encode()).hexdigest()[:10]


def _fix_script_ext(info: dict) -> None:
    """A direct video served from e.g. stream.php?file=… takes "php" as its extension
    from the URL, which yt-dlp refuses to write. Name it by its content type instead."""
    for f in [info, *(info.get("formats") or [])]:
        ext = f.get("ext")
        if ext and ext not in _SAFE_EXTS:
            guess = yt_dlp.utils.mimetype2ext(f"video/{f.get('format_id') or ''}")
            f["ext"] = guess if guess in _SAFE_EXTS else ("m4a" if f.get("vcodec") == "none" else "mp4")


def _segmented_only(info: dict) -> bool:
    formats = info.get("formats") or [info]
    protos = {str(f.get("protocol") or "") for f in formats}
    return bool(protos) and not any(p in ("http", "https") for p in protos)


def probe(url: str, o: Options | None = None) -> dict:
    """Fetch metadata + the format table without downloading anything."""
    o = o or Options()
    info = extract(url, o)
    _remember(url, o, info)
    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        return {
            "kind": "playlist",
            "title": info.get("title") or "playlist",
            "count": len(entries),
            "url": url,
            "entries": [
                {
                    "title": e.get("title"),
                    "url": e.get("webpage_url") or e.get("url"),
                    "duration": e.get("duration"),
                }
                for e in entries
            ],
        }
    assert_no_drm(info)
    return {
        "kind": "video",
        "url": info.get("webpage_url") or url,
        "id": info.get("id"),
        "title": info.get("title"),
        "uploader": info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "extractor": info.get("extractor_key"),
        "is_live": bool(info.get("is_live")),
        "formats": [_slim_format(f) for f in (info.get("formats") or []) if not _fmt_has_drm(f)],
    }


def _slim_format(f: dict) -> dict:
    size = f.get("filesize") or f.get("filesize_approx")
    return {
        "format_id": f.get("format_id"),
        "ext": f.get("ext"),
        "height": f.get("height"),
        "width": f.get("width"),
        "fps": f.get("fps"),
        "vcodec": f.get("vcodec"),
        "acodec": f.get("acodec"),
        "abr": f.get("abr"),
        "tbr": f.get("tbr"),
        "protocol": f.get("protocol"),
        "filesize": size,
        "note": f.get("format_note"),
    }


# ---------------------------------------------------------------- sections


LAYOUTS: dict[str, str] = {
    "flat": "%(title)s [%(id)s].%(ext)s",
    "uploader": "%(uploader,channel,extractor)s/%(title)s [%(id)s].%(ext)s",
    # Plex-ish: series folder, season folder, numbered episode when the site
    # exposes those fields, falling back to the playlist position or title.
    "plex": "%(series,album,uploader,channel)s/Season %(season_number,release_year|1)s/"
            "%(series,album,uploader,channel)s - S%(season_number|1)02dE"
            "%(episode_number,playlist_index|1)02d - %(episode,title)s.%(ext)s",
}


def parse_timestamp(s: str) -> float:
    """'90' | '1:30' | '01:02:03' | '1:30.5' -> seconds."""
    s = s.strip()
    if not s:
        return 0.0
    parts = s.split(":")
    if len(parts) > 3:
        raise ValueError(f"bad timestamp: {s}")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p or 0)
    return total


def parse_section(spec: str) -> tuple[float, float | None]:
    """'1:30-4:00' -> (90.0, 240.0). Open ended: '1:30-' -> (90.0, None)."""
    spec = spec.strip().lstrip("*")
    if "-" not in spec:
        raise ValueError("section needs START-END, e.g. 1:30-4:00")
    a, b = spec.split("-", 1)
    start = parse_timestamp(a)
    end = parse_timestamp(b) if b.strip() else None
    if end is not None and end <= start:
        raise ValueError(f"section end ({b}) must be after start ({a})")
    return start, end


# ---------------------------------------------------------------- postprocess


def _postprocessors(o: Options) -> list[dict]:
    pp: list[dict] = []
    if o.sponsorblock:
        pp.append({"key": "SponsorBlock", "categories": {"sponsor", "selfpromo"}})
        pp.append({"key": "ModifyChapters", "remove_sponsor_segments": ["sponsor", "selfpromo"]})
    if o.audio_only:
        pp.append({
            "key": "FFmpegExtractAudio",
            "preferredcodec": o.audio_codec,
            "preferredquality": "0",
        })
    if o.remux and not o.audio_only:
        pp.append({"key": "FFmpegVideoRemuxer", "preferedformat": o.remux})
    if o.embed_subs and not o.audio_only:
        pp.append({"key": "FFmpegEmbedSubtitle"})
    if o.metadata:
        pp.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
    if o.thumbnail:
        pp.append({"key": "EmbedThumbnail"})
    if o.split_chapters:
        pp.append({"key": "FFmpegSplitChapters", "force_keyframes": False})
    return pp


def build_opts(o: Options, hooks: list | None = None) -> dict[str, Any]:
    opts = _base_opts(o)
    # An explicit template wins; otherwise the layout picks one.
    template = o.template if o.template != Options.template else LAYOUTS.get(o.layout, o.template)
    opts.update({
        "format": o.selector(),
        "paths": {"home": o.out_dir},
        "outtmpl": {"default": template},
        "merge_output_format": o.remux or "mp4",
        "writesubtitles": o.subtitles or o.embed_subs,
        "writeautomaticsub": o.subtitles or o.embed_subs,
        "subtitleslangs": [s.strip() for s in o.sub_langs.split(",") if s.strip()],
        "writethumbnail": o.thumbnail,
        "postprocessors": _postprocessors(o),
        "progress_hooks": hooks or [],
        "postprocessor_hooks": hooks or [],
    })
    if o.section:
        start, end = parse_section(o.section)
        opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(start, end)])
        # Cut on real keyframes so the clip starts where asked instead of at the
        # preceding keyframe, which can be seconds earlier.
        opts["force_keyframes_at_cuts"] = True
    if o.live_from_start:
        opts["live_from_start"] = True
    if o.live_duration:
        # yt-dlp has no duration cap of its own; ffmpeg's -t stops cleanly and
        # leaves a playable container, which killing a native download does not.
        opts["external_downloader"] = {"default": "ffmpeg"}
        opts["external_downloader_args"] = {"ffmpeg_o": ["-t", str(o.live_duration)]}
    if not have_ffmpeg():
        key = "audio" if o.audio_only else o.fmt
        # A raw selector/format_id we don't recognise is passed through untouched —
        # the user asked for something specific; only presets get downgraded.
        opts["format"] = SINGLE_FILE_PRESETS.get(key, o.selector())
        opts["postprocessors"] = []
        opts.pop("merge_output_format", None)
    return opts


# ---------------------------------------------------------------- job manager


@dataclass
class Job:
    id: str
    url: str
    opts: Options
    title: str = ""
    thumbnail: str = ""
    status: str = "queued"  # queued|probing|downloading|processing|done|error|cancelled
    percent: float = 0.0
    speed: float = 0.0
    eta: int = 0
    downloaded: int = 0
    total: int = 0
    filename: str = ""
    error: str = ""
    started: float = field(default_factory=time.time)
    finished: float = 0.0
    tries: int = 1
    replaces: str = ""  # id of the failed job this one superseded
    _external_failed: bool = False
    _hooked: bool = False
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)
    _procs: list = field(default_factory=list, repr=False)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "url": self.url,
            "title": self.title or self.url,
            "thumbnail": self.thumbnail,
            "status": self.status,
            "percent": round(self.percent, 1),
            "speed": self.speed,
            "eta": self.eta,
            "downloaded": self.downloaded,
            "total": self.total,
            "filename": self.filename,
            "error": self.error,
            "started": self.started,
            "finished": self.finished,
            "tries": self.tries,
            "replaces": self.replaces,
            "format": self.opts.fmt,
            "out_dir": self.opts.out_dir,
            "downloader": self.opts.downloader,
            "external_failed": self._external_failed,
        }


class Gate:
    """A semaphore whose capacity can change while jobs are already waiting.

    threading.Semaphore is fixed at construction, so raising the concurrent
    download limit from the settings sheet would not reach anything already
    queued. Lowering it never interrupts a download in flight; the extra workers
    simply stop being replaced as they finish.
    """

    def __init__(self, limit: int) -> None:
        self._cond = threading.Condition()
        self._limit = max(1, int(limit))
        self._held = 0

    @property
    def limit(self) -> int:
        return self._limit

    def set_limit(self, n: int) -> None:
        with self._cond:
            self._limit = max(1, int(n))
            self._cond.notify_all()

    def __enter__(self) -> "Gate":
        with self._cond:
            while self._held >= self._limit:
                self._cond.wait()
            self._held += 1
        return self

    def __exit__(self, *exc) -> None:
        with self._cond:
            self._held -= 1
            self._cond.notify_all()


class Manager:
    """Bounded thread pool of downloads with live progress per job."""

    def __init__(self, workers: int = 3, on_change=None, on_finish=None) -> None:
        self.jobs: dict[str, Job] = {}
        self.order: list[str] = []
        self._lock = threading.Lock()
        self._sem = Gate(workers)
        self._counter = itertools.count()
        # on_change: queue membership or job status changed (used to persist).
        # on_finish: a job reached a terminal state (used to notify).
        self.on_change = on_change
        self.on_finish = on_finish

    def _changed(self) -> None:
        if self.on_change:
            try:
                self.on_change(self)
            except Exception:  # noqa: BLE001
                pass

    # -- public API
    def submit(self, url: str, o: Options) -> Job:
        job = Job(id=f"{next(self._counter)}-{uuid.uuid4().hex[:6]}", url=url, opts=o)
        with self._lock:
            self.jobs[job.id] = job
            self.order.append(job.id)
        self._changed()
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job

    def list(self) -> list[dict]:
        with self._lock:
            return [self.jobs[i].as_dict() for i in self.order]

    def get(self, jid: str) -> Job | None:
        return self.jobs.get(jid)

    def cancel(self, jid: str) -> bool:
        job = self.jobs.get(jid)
        if not job or job.status in ("done", "error", "cancelled"):
            return False
        job._cancel.set()
        for p in job._procs:
            if p.poll() is None:
                p.kill()  # aria2c sends no progress, so the hook alone would wait for it to finish
        if job.status == "queued":
            job.status = "cancelled"
            job.finished = time.time()
        self._changed()
        return True

    def set_workers(self, n: int) -> None:
        """Change how many downloads may run at once, taking effect immediately."""
        self._sem.set_limit(n)

    @property
    def workers(self) -> int:
        return self._sem.limit

    def remove(self, jid: str) -> bool:
        """Drop one finished job from the list (never its file). False if still live; KeyError if unknown."""
        with self._lock:
            job = self.jobs[jid]
            if job.status not in ("done", "error", "cancelled"):
                return False
            self.order.remove(jid)
            del self.jobs[jid]
        self._changed()
        return True

    def clear_finished(self) -> int:
        with self._lock:
            dead = [i for i in self.order if self.jobs[i].status in ("done", "error", "cancelled")]
            for i in dead:
                self.order.remove(i)
                self.jobs.pop(i, None)
        self._changed()
        return len(dead)

    # -- worker
    def _run(self, job: Job) -> None:
        with self._sem:
            if job._cancel.is_set():
                job.status, job.finished = "cancelled", time.time()
                return
            poller: threading.Thread | None = None
            try:
                job.status = "probing"
                info = _cached_or_extract(job.url, job.opts)
                if info.get("_type") != "playlist":
                    assert_no_drm(info)
                if info.get("direct") or info.get("extractor_key") == "Generic":
                    _name_direct(info, job.title, job.url)
                job.title = info.get("title") or job.url
                job.thumbnail = info.get("thumbnail") or ""
                job.status = "downloading"
                os.makedirs(job.opts.out_dir, exist_ok=True)
                if external_active(job.opts):
                    # aria2c runs the transfer itself, so yt-dlp's progress hooks
                    # stay silent. Watch the growing file instead.
                    job.total = _expected_size(info, job.opts)
                    poller = threading.Thread(target=self._poll_disk, args=(job,), daemon=True)
                    poller.start()
                try:
                    self._download(job, info)
                except DownloadError:
                    if not external_active(job.opts) or job._cancel.is_set():
                        raise
                    # aria2c fails outright on hosts that ignore Range requests.
                    # The native downloader handles those, so retry once there.
                    job._external_failed = True
                    job.opts = replace(job.opts, downloader="native")
                    job.percent, job.downloaded = 0.0, 0
                    self._download(job, info)
                if job.status != "cancelled":
                    job.status, job.percent = "done", 100.0
            except Cancelled:
                job.status, job.error = "cancelled", ""
            except DrmProtected as e:
                job.status, job.error = "error", f"DRM: {e}"
            except DownloadError as e:
                msg = str(e)
                job.status = "cancelled" if job._cancel.is_set() or "cancel" in msg.lower() else "error"
                job.error = "" if job.status == "cancelled" else _clean(msg)
            except Exception as e:  # noqa: BLE001 - surface anything to the UI
                job.status, job.error = "error", _clean(f"{type(e).__name__}: {e}")
            finally:
                job.finished = time.time()
                self._changed()
                if self.on_finish:
                    try:
                        self.on_finish(job)
                    except Exception:  # noqa: BLE001
                        pass

    def _download(self, job: Job, info: dict) -> None:
        _WORKER.job = job
        try:
            _download_info(info, job.opts, [lambda d: self._hook(job, d)])
        finally:
            _WORKER.job = None

    def _poll_disk(self, job: Job) -> None:
        """Synthesize progress from file growth while an external downloader runs."""
        prev, prev_t = 0, time.time()
        while job.status in ("downloading", "processing") and not job._cancel.is_set():
            time.sleep(0.5)
            if job._hooked:
                return  # yt-dlp is reporting real progress (e.g. HLS under "auto")
            size = _largest_recent(job.opts.out_dir, since=job.started)
            now = time.time()
            if size > prev:
                dt = max(now - prev_t, 1e-3)
                job.speed = (size - prev) / dt
                job.downloaded = size
                if job.total:
                    job.percent = min(99.0, 100.0 * size / job.total)
                    job.eta = int((job.total - size) / job.speed) if job.speed else 0
                prev, prev_t = size, now

    def _hook(self, job: Job, d: dict) -> None:
        if job._cancel.is_set():
            raise Cancelled("cancelled by user")
        st = d.get("status")
        if st == "downloading":
            job._hooked = True
            job.status = "downloading"
            job.downloaded = d.get("downloaded_bytes") or 0
            job.total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            job.speed = d.get("speed") or 0.0
            job.eta = d.get("eta") or 0
            if job.total:
                job.percent = 100.0 * job.downloaded / job.total
            elif d.get("fragment_index") and d.get("fragment_count"):
                job.percent = 100.0 * d["fragment_index"] / d["fragment_count"]
            if d.get("filename"):
                job.filename = d["filename"]
        elif st == "finished":
            job.percent = 100.0
            job.status = "processing"
            if d.get("filename"):
                job.filename = d["filename"]
        elif d.get("postprocessor"):
            job.status = "processing"
            fp = (d.get("info_dict") or {}).get("filepath")
            if fp:
                job.filename = fp


def _largest_recent(path: str, since: float = 0.0) -> int:
    """Size of the biggest file in `path` touched at or after `since`.

    Deliberately not a sum: a download in flight is briefly present twice, as
    `foo.mp4.part` and as `foo.mp4`, and summing reports more bytes than exist.
    """
    biggest = 0
    try:
        with os.scandir(path) as it:
            for e in it:
                try:
                    st = e.stat()
                except OSError:
                    continue
                if e.is_file() and st.st_mtime >= since - 1:
                    biggest = max(biggest, _on_disk(st))
    except OSError:
        return 0
    return biggest


def _on_disk(st: os.stat_result) -> int:
    """Bytes actually written. aria2c writes pieces at scattered offsets, so a file's
    apparent size runs far ahead of its data; allocated blocks count what is there.
    Windows has no st_blocks."""
    blocks = getattr(st, "st_blocks", None)
    return st.st_size if blocks is None else min(st.st_size, blocks * 512)


_LEFTOVER = re.compile(r"(\.part(-Frag\d+(\.part)?)?|\.aria2|\.ytdl|\.temp|\.f\d+(-\w+)?\.\w+)$")


def resumable(jobs) -> tuple[str, ...]:
    """Name stems of unfinished jobs still in the list: their pieces are what Try again
    resumes from. "Title [id].f401.mp4" -> "Title [id]"."""
    stems = []
    for j in jobs:
        if j.status != "done" and j.filename:
            stem = os.path.splitext(os.path.basename(j.filename))[0]
            stems.append(re.sub(r"\.f\d+(-\w+)?$", "", stem))
    return tuple(stems)


def leftovers(path: str, quiet_for: float = 600.0, keep: tuple[str, ...] = ()) -> list[tuple[str, int]]:
    """Unfinished pieces in `path`: .part files, stream fragments, aria2 control files,
    unmerged video/audio streams. Anything written in the last `quiet_for` seconds is
    skipped, since a running download touches its files every few seconds. Names
    starting with a `keep` stem belong to a job that can still resume."""
    out = []
    cutoff = time.time() - quiet_for
    try:
        with os.scandir(path) as it:
            for e in it:
                try:
                    st = e.stat()
                except OSError:
                    continue
                if (e.is_file() and _LEFTOVER.search(e.name) and st.st_mtime < cutoff
                        and not (keep and e.name.startswith(keep))):
                    out.append((e.path, _on_disk(st)))
    except OSError:
        return []
    return out


def trash(paths: list[str]) -> int:
    """Move files to the Trash (recoverable from Finder). Returns how many moved."""
    from Foundation import NSFileManager, NSURL  # macOS only; vidgrab is Mac-only

    fm, n = NSFileManager.defaultManager(), 0
    for p in paths:
        ok, _, _ = fm.trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(p), None, None)
        n += bool(ok)
    return n


def _expected_size(info: dict, o: Options) -> int:
    """Best-effort final size, for percentages when yt-dlp reports none."""
    formats = info.get("formats") or []
    if not formats:
        return 0
    exact = next((f for f in formats if str(f.get("format_id")) == str(o.fmt)), None)
    if exact and exact.get("filesize"):
        return int(exact["filesize"])
    known = [f["filesize"] for f in formats if f.get("filesize")]
    return int(max(known)) if known else 0


def _clean(msg: str) -> str:
    msg = msg.replace("ERROR: ", "").strip()
    return msg.splitlines()[0][:400] if msg else "unknown error"


# ---------------------------------------------------------------- blocking API


def download(url: str, o: Options, on_progress=None) -> str:
    """Synchronous single download. Returns the final file path."""
    result: dict[str, str] = {}

    def hook(d: dict) -> None:
        if d.get("status") == "finished" and d.get("filename"):
            result["path"] = d["filename"]
        fp = (d.get("info_dict") or {}).get("filepath")
        if fp:
            result["path"] = fp
        if on_progress:
            on_progress(d)

    info = extract(url, o)
    if info.get("_type") != "playlist":
        assert_no_drm(info)  # before we write anything to disk
    os.makedirs(o.out_dir, exist_ok=True)
    _download_info(info, o, [hook])
    return result.get("path", "")


def ffmpeg_version() -> str:
    if not have_ffmpeg():
        return ""
    try:
        out = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=10)
        # Shim wrappers (mise, asdf) sometimes route the banner to stderr.
        text = out.stdout or out.stderr
        return text.splitlines()[0] if text.strip() else "ffmpeg"
    except Exception:  # noqa: BLE001
        return "ffmpeg"


def engine_info() -> dict:
    from . import engine_update

    return {
        "yt_dlp": yt_dlp.version.__version__,
        # Which copy of yt-dlp is loaded: the one frozen into the app, one the
        # user updated to, or whatever the environment provides.
        "yt_dlp_source": engine_update.active_source(),
        "python": sys.version.split()[0],
        "ffmpeg": ffmpeg_version(),
        "aria2c": "yes" if have_aria2() else "",
        "default_dir": DEFAULT_DIR,
        "presets": list(PRESETS),
    }
