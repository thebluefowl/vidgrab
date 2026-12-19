// Pure helpers for telling the real video from ads, previews and segments.
// No chrome.* in here, so `node --test` can exercise it.

const VOLATILE = new Set(['token', 'expires', 'expire', 'exp', 'sig', 'signature', 'hdnts', 'hdntl', 'policy',
  'key-pair-id', 'e', 't', 'st', 'hash', 'auth', 'authtoken', 'md5', 'x-amz-signature', 'x-amz-date',
  'x-amz-expires', 'x-amz-security-token', 'x-amz-credential'])
const MANIFEST_TYPES = new Set(['application/vnd.apple.mpegurl', 'application/x-mpegurl', 'audio/mpegurl',
  'audio/x-mpegurl', 'application/dash+xml'])
const VIDEO_EXT = /\.(mp4|webm|mkv|mov|m4v)$/i
const SEGMENT_EXT = /\.(ts|m4s|m4f|aac|cmfv|cmfa)$/i
const SEGMENT_NAME = /(^|\/)init[^/]*\.mp4$|(^|\/)(seg|segment|chunk|frag|fragment)[-_]?\d+[^/]*\.(mp4|m4v)$|[-_]\d+\.m4s$/i
const SEGMENT_TYPES = /^(video\/mp2t|video\/iso\.segment|video\/vnd\.dlna\.mpeg-tts|audio\/)/
const AD_HOST = /(doubleclick|googlesyndication|googleadservices|imasdk|adservice|adserver|adnxs|adsystem|exoclick|exosrv|trafficjunky|juicyads|trafficstars|popads)/i
const AD_PATH = /(\/ads?\/|[/_.-]vast[/_.?-]|vast\d?\.xml|[/_.-]ad[s]?[_.-]\d|preroll|midroll|adserve)/i
const PREVIEW = /(preview|thumb|teaser|trailer|hover|sprite)/i
export const MIN_FILE = 1024 * 1024
const PREVIEW_FILE = 5 * 1024 * 1024

const pathOf = (url) => url.split(/[?#]/)[0]
export const dirOf = (url) => pathOf(url).replace(/[^/]*$/, '')

// For comparison only: send the original URL, never this one.
export function normalizeUrl(url) {
  try {
    const u = new URL(url)
    u.hash = ''
    for (const k of [...u.searchParams.keys()]) if (VOLATILE.has(k.toLowerCase())) u.searchParams.delete(k)
    u.searchParams.sort()
    return u.href
  } catch {
    return url
  }
}

function parseAttrs(s) {
  const out = {}
  for (const m of s.matchAll(/([A-Z0-9-]+)=("[^"]*"|[^,]*)/g)) out[m[1]] = m[2].replace(/^"|"$/g, '')
  return out
}

function resolve(ref, base) {
  try { return new URL(ref, base).href } catch { return ref }
}

const VIDEO_CODEC = /avc|hvc|hev|vp0?9|av01|dvh|mp4v/i
const DRM_KEY = /fairplay|streamingkeydelivery|widevine|playready|edef8ba9|9a04f079/i

export function parseHls(text, base = '') {
  const lines = text.split(/\r?\n/).map((l) => l.trim())
  if (!lines[0]?.startsWith('#EXTM3U')) return null
  const out = { kind: 'media', variants: [], duration: 0, live: true, drm: false, audioOnly: false, maxHeight: 0 }
  let pending = null
  for (const line of lines) {
    if (line.startsWith('#EXT-X-STREAM-INF:')) pending = parseAttrs(line.slice(18))
    else if (line.startsWith('#EXTINF:')) out.duration += parseFloat(line.slice(8)) || 0
    else if (line.startsWith('#EXT-X-ENDLIST')) out.live = false
    else if (line.startsWith('#EXT-X-KEY:') || line.startsWith('#EXT-X-SESSION-KEY:')) {
      const a = parseAttrs(line.slice(line.indexOf(':') + 1))
      if (/^SAMPLE-AES/.test(a.METHOD || '') || DRM_KEY.test(a.KEYFORMAT || '')) out.drm = true
    } else if (line && !line.startsWith('#') && pending) {
      const [w, h] = (pending.RESOLUTION || '').split('x').map(Number)
      out.variants.push({ url: resolve(line, base), width: w || 0, height: h || 0,
        bandwidth: Number(pending.BANDWIDTH) || 0, codecs: pending.CODECS || '' })
      pending = null
    }
  }
  if (out.variants.length) {
    out.kind = 'master'
    out.live = null // a master says nothing about live; its playlists do
    out.maxHeight = Math.max(...out.variants.map((v) => v.height))
    out.audioOnly = out.variants.every((v) => !v.height && v.codecs && !VIDEO_CODEC.test(v.codecs))
  }
  return out
}

function parseIso(s) {
  const m = /P(?:(\d+)D)?(?:T(?:([\d.]+)H)?(?:([\d.]+)M)?(?:([\d.]+)S)?)?/.exec(s || '')
  return m ? (+m[1] || 0) * 86400 + (+m[2] || 0) * 3600 + (+m[3] || 0) * 60 + (+m[4] || 0) : 0
}

export function parseDash(text) {
  if (!/<MPD[\s>]/.test(text)) return null
  const heights = [...text.matchAll(/\bheight="(\d+)"/g)].map((m) => +m[1])
  const maxHeight = heights.length ? Math.max(...heights) : 0
  return {
    kind: 'dash',
    periods: (text.match(/<Period[\s>]/g) || []).length,
    duration: parseIso(/mediaPresentationDuration="([^"]+)"/.exec(text)?.[1]),
    live: /<MPD[^>]*type="dynamic"/.test(text),
    drm: /<ContentProtection/.test(text),
    maxHeight,
    audioOnly: !maxHeight && /(contentType|mimeType)="audio/.test(text) && !/(contentType|mimeType)="video/.test(text),
  }
}

// What one response is. kind: 'manifest' | 'file' | 'segment' | ''.
export function classify({ url, contentType = '', status = 200, contentLength = 0, contentRange = '' }) {
  const type = contentType.split(';')[0].trim().toLowerCase()
  const path = pathOf(url)
  const total = Number(contentRange.split('/')[1]) || 0
  const size = total || Number(contentLength) || 0
  const base = { size, partial: status === 206 }
  if (MANIFEST_TYPES.has(type) || /\.(m3u8|mpd)$/i.test(path)) {
    return { ...base, kind: 'manifest', dash: /dash\+xml/.test(type) || /\.mpd$/i.test(path) }
  }
  if (SEGMENT_EXT.test(path) || SEGMENT_NAME.test(path) || SEGMENT_TYPES.test(type)) return { ...base, kind: 'segment' }
  const isFile = type.startsWith('video/') || ((type === 'application/octet-stream' || !type) && VIDEO_EXT.test(path))
  if (!isFile) return { ...base, kind: '' }
  // A known size under 1 MB is a clip or a chunk, never the video.
  if (size && size < MIN_FILE) return { ...base, kind: 'segment' }
  return { ...base, kind: 'file' }
}

export function videoScore(v) {
  const area = (v.vw || 0) * (v.vh || 0)
  let s = Math.min(100, (area / 230400) * 100)
  if (!area) s -= 80
  if (area < 160 * 90) s -= 50
  if (v.playing) s += 30
  if (v.muted) s -= 25
  return s
}

export function mainVideo(videos) {
  let best = null
  for (const v of videos || []) if (videoScore(v) > 0 && (!best || videoScore(v) > videoScore(best))) best = v
  return best
}

// Drop media playlists that belong to a master we also saw.
export function collapse(streams) {
  const kids = new Set(streams.flatMap((s) => s.children || []))
  return streams.filter((s) => !kids.has(s.key))
}

function recentHits(s, segs, now) {
  if (s.kind === 'file') return now - s.lastAt < 30000 ? s.hits : 0
  const dirs = s.dirs || []
  return segs.filter((g) => now - g.at < 30000 && dirs.some((d) => g.dir.startsWith(d) || d.startsWith(g.dir))).length
}

// Highest score first. `main` is set on at most the top entry, only if it is clean and
// has real evidence (video match or segments being fetched).
export function rank(streams, videos, segs = [], now = Date.now()) {
  const list = collapse(streams)
  const mv = mainVideo(videos)
  const lonelyManifest = list.filter((s) => s.kind !== 'file').length === 1
  const hits = list.map((s) => recentHits(s, segs, now))
  if (lonelyManifest && !hits.some(Boolean)) {
    const i = list.findIndex((s) => s.kind !== 'file')
    hits[i] = segs.filter((g) => now - g.at < 30000).length
  }
  const longest = Math.max(0, ...list.filter((s) => !s.drm && !AD_HOST.test(s.url)).map((s) => s.duration || 0))
  const ranked = list.map((s, i) => {
    const reasons = []
    let score = s.kind === 'file' ? 20 : 30
    if (s.drm) { reasons.push('DRM — can’t save'); score -= 1000 }
    if (s.audioOnly) { reasons.push('Audio only'); score -= 200 }
    const host = (() => { try { return new URL(s.url).hostname } catch { return '' } })()
    if (AD_HOST.test(host) || AD_PATH.test(pathOf(s.url))) { reasons.push('Ad'); score -= 500 }
    else if (PREVIEW.test(pathOf(s.url)) ||
      (s.kind === 'file' && s.size && s.size < PREVIEW_FILE && !(s.duration >= 30)) ||
      (s.duration && s.duration < 30 && longest > s.duration)) { reasons.push('Preview'); score -= 150 }
    score += (Math.min(s.height || 0, 2160) / 2160) * 20
    if (mv) {
      const vd = mv.duration
      if (s.duration && Number.isFinite(vd) && Math.abs(vd - s.duration) <= 2) score += 80
      else if (s.live && !Number.isFinite(vd)) score += 60
      if (mv.src && normalizeUrl(mv.src) === s.key) score += 100
    }
    if (hits[i]) score += 30
    return { s, score, reasons, evidence: hits[i] > 0 || (mv && score >= 80) }
  }).sort((a, b) => b.score - a.score)
  const top = ranked[0]
  if (top && !top.reasons.length && top.score >= 50 && top.evidence) top.main = true
  return ranked
}

export function fmtDuration(sec) {
  if (!sec || !Number.isFinite(sec)) return ''
  const t = Math.round(sec), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60
  const p = (n) => String(n).padStart(2, '0')
  return h ? `${h}:${p(m)}:${p(s)}` : `${m}:${p(s)}`
}

// A plain object the popup can show.
export function describe(r) {
  const s = r.s
  const type = s.kind === 'hls' ? 'HLS' : s.kind === 'dash' ? 'DASH' : /\.webm(?:[?#]|$)/i.test(s.url) ? 'WebM' : 'MP4'
  return {
    url: s.url, main: !!r.main, drm: !!s.drm, reasons: r.reasons, type,
    res: s.height ? `${s.height}p` : '', live: !!s.live,
    duration: s.live ? 'live' : fmtDuration(s.duration),
    size: s.size ? `${(s.size / 1048576).toFixed(1)} MB` : '',
  }
}
