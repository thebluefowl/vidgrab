# vidgrab capture extension

This Manifest V3 extension scans the active Chrome tab for the page URL, media
elements, and visible `.m3u8`/`.mpd`/media requests. Choose **Send** and it
hands the URL to the running vidgrab, together with that tab's cookies, this
browser's exact User-Agent, and the page as referer. The download then uses your
existing browser session, so a site that already let you in accepts it too.

## How it finds the video

The service worker watches response headers (observe only) and classifies by
Content-Type/Content-Range, not just file extension. Segments (`.ts`, `.m4s`,
`init.mp4`, small ranged chunks) are never candidates; they count as evidence
that a stream is playing. HLS/DASH manifests are fetched with your cookies and
parsed (variants, duration, live vs VOD, DRM). Every frame reports its `<video>`
elements (size, visibility, playing, muted, duration) so the stream whose
duration matches the biggest playing video wins; ads, previews, audio-only and
DRM streams are demoted and labelled in the popup. Volatile query params
(token, expires, sig...) are ignored only to dedupe. Run the unit tests with
`node --test extension/detect.test.mjs`.

All of this is kept in browser session memory (max 30 streams per tab), cleared
when the tab navigates or closes, and sent to vidgrab only when you press Send
(or during an auto-capture you started).

vidgrab must already be running on `http://127.0.0.1:8719`.

## Load and connect it

1. Open `brave://extensions` (or `chrome://extensions`), enable **Developer
   mode**, choose **Load unpacked**, and select this `extension/` directory
   (vidgrab Settings, Browser extension, shows its path). Once only.
2. In vidgrab open Settings, Browser extension, and choose **Connect
   extension**. vidgrab opens `/pair?code=...` in your browser; a content
   script hands the one-time code (valid 120 s, single use) to the extension,
   which exchanges it for the token. The page says "Connected". The page
   itself never contains the token.
3. Fallback: **Copy token** in vidgrab, then paste it in the popup.

## Auto-capture for failed downloads

On a failed job choose **Open in <Browser>**. vidgrab opens the page with
`#vidgrab-capture=<ticket>` (one-time, 10 minutes). The extension removes the
fragment before the site sees it, watches only that tab's network responses
for a stream manifest (`.m3u8`/`.mpd`) or a video file over 1 MB, and sends
the best one to vidgrab with the tab's cookies, User-Agent and referer. The
new job replaces the failed one. Pass any bot check in the tab; it keeps
watching for 10 minutes, then gives up. One send per watch.

## Security

- vidgrab refuses any request with a foreign `Origin` or a non-local `Host`.
  The extension may only call `POST /api/enqueue`, and only with the
  `X-Vidgrab-Token` header. The token lives in the vidgrab state directory
  (mode 0600) and is only given to the vidgrab UI or local tools, never to an
  extension or a website.
- Cookies go only to `127.0.0.1:8719`. vidgrab writes them to a private 0600
  file for that job and deletes it when the job is removed or cleared (kept
  until then so Retry still works). Cookie values are never logged.
- Permissions: `cookies`, `storage`, `tabs` and `webRequest` (observe only, no blocking), plus `host_permissions` for vidgrab and
  `http(s)://*/*`. The wide host access is needed only because
  `chrome.cookies.getAll` can read just the sites you have granted, and a video
  can be on any site. Cookies are read only when you press Send.
