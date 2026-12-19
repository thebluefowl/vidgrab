# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

The main surface is the macOS desktop app: a pywebview window (about 880×820,
transparent inset title bar with traffic lights) around the same page the browser
UI serves at `http://127.0.0.1:8719`. The browser tab is secondary but must work.
Mac only: no iOS app is planned (decided 2026-12-19).

## Users

Public open-source users who install vidgrab from GitHub: a mix of people who just
want to paste a link and get a file, and power users who need formats, cookies,
proxies and stream tricks. Simple by default, depth one click away.

## Product Purpose

Save streaming video from the web to a local file: progressive files, HLS (`.m3u8`),
DASH (`.mpd`) and any site yt-dlp has an extractor for. Success is a pasted link
becoming a playable file in the download folder, with honest progress and a clear
reason when it can't.

## Positioning

A local, private front end to yt-dlp: no account, no cloud, nothing leaves the
machine. One engine behind a desktop window, a browser UI, a CLI and a Chrome
capture extension. It refuses DRM-protected streams before writing anything.

## Operating Context

- Links arrive by paste, drag-and-drop, clipboard watching, `?url=` handoff and the
  Chrome extension.
- Downloads run in a queue (default 3 at once) that survives restarts and resumes
  from partial files.
- Finished files open in the system player or are revealed in Finder.

## Capabilities and Constraints

- Per-download options: quality preset or a pinned exact format (from "Check link"),
  audio only, subtitles (separate or embedded), cover image, SponsorBlock, playlist,
  split chapters, trim a section, live capture from start or for a duration, folder
  layout, folder.
- Advanced per-download: browser cookies, referer, proxy, transfer method
  (auto / built-in / aria2c), parallel pieces, speed limit, container, filename pattern.
- App settings: theme (auto/light/dark), default folder, default quality,
  notifications, clipboard watching, concurrent downloads, resume on launch,
  engine (yt-dlp) update.
- The UI talks only to the local JSON API in `frontend/src/api.ts`; it polls the job
  list about every 700ms. The native folder picker exists only in the desktop window.
- ffmpeg may be missing (quality is then limited); aria2c is optional.

## Brand Commitments

- Name: **vidgrab**, lower case.
- Voice: plain English, no jargon in primary UI ("Save video", "Try again",
  "Show file"); technical names appear only in advanced places.

## Evidence on Hand

None. No users, testimonials or benchmarks to show; do not invent any.

## Product Principles

1. Paste, save, done: the one-link path needs no decisions.
2. Depth is available but never in the way.
3. Honest status: real progress, real reasons for failure.
4. Local and private by default.
5. No DRM circumvention, ever.
