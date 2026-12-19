import type { JobStatus } from './types'

/** Plain words for machine states. The UI never says "probing". */
export const WORDS: Record<JobStatus, string> = {
  queued: 'Waiting its turn',
  probing: 'Reading the link',
  downloading: 'Saving',
  processing: 'Finishing up',
  done: 'Saved',
  error: "Couldn't save",
  cancelled: 'Stopped',
}

const LIVE: JobStatus[] = ['queued', 'probing', 'downloading', 'processing']

export const isLive = (status: JobStatus) => LIVE.includes(status)

export function size(n: number | null | undefined): string {
  if (!n) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0
  let v = n
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024
    i++
  }
  return `${v.toFixed(i > 1 ? 1 : 0)} ${units[i]}`
}

export function clock(seconds: number | null | undefined): string {
  if (!seconds) return ''
  const s = Math.round(seconds)
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return (h ? `${h}h ` : '') + (h || m ? `${m}m ` : '') + `${s % 60}s`
}

export const shortenHome = (p: string) => p.replace(/^\/Users\/[^/]+/, '~')

// ---- turning engine errors into something actionable
// yt-dlp's wording is accurate and unhelpful. Each entry says what went wrong
// (text), a short headline and list tag, which control fixes it, and whether
// pressing Try again can help. The raw text stays visible in the detail pane.
export type Fix = 'cookies' | 'proxy' | 'none'
export interface Failure {
  text: string
  head: string
  tag: string
  fix: Fix
  retry: boolean
  /** Network trouble reads orange; everything else red. */
  warn: boolean
}
const F = (text: string, head: string, tag: string, fix: Fix, retry = true, warn = false): Failure => ({
  text, head, tag, fix, retry, warn,
})
const EXPLAIN: [RegExp, Failure][] = [
  [/ThrottledDownload|below throttle limit/i,
    F('The site slowed to a crawl. Try again usually gets a faster connection.', 'Slowed down', 'Slow', 'none')],
  [/DRM|drm-protected/i,
    F('This video is encrypted (DRM). vidgrab does not break DRM, so it cannot be saved.', 'Protected by DRM', 'DRM', 'none', false)],
  [/sign in|login required|private video|members-only|account/i,
    F('This needs an account. Sign in with cookies from the browser you watch it in.', 'Needs sign-in', 'Sign-in', 'cookies')],
  [/\[SSL\]|SSLError|SSL_ERROR|ssl\.c/i,
    F('Could not connect to the site. Your network may be blocking it; a proxy or VPN usually gets through.', "Can't reach the site", 'No route', 'proxy', true, true)],
  [/cloudflare|anti-bot/i,
    F('The site’s bot check stopped vidgrab. Open the page once in your browser, then let vidgrab use that browser’s cookies.', 'Blocked by the site', 'Blocked', 'cookies')],
  [/403|forbidden/i,
    F('The site refused the download. Signing in with your browser’s cookies usually fixes it.', 'Blocked by the site', 'Blocked', 'cookies')],
  [/404|not found|no longer available|removed/i,
    F('That video is gone — the link is dead.', 'Link is dead', 'Dead link', 'none', false)],
  [/not available in your country|geo.?restrict|geo.?block/i,
    F('Blocked in your region. A proxy may get around it.', 'Blocked in your region', 'Region', 'proxy')],
  [/unsupported url|no video|unable to extract/i,
    F('vidgrab could not find a video on that page. Try the link to the video itself rather than the page around it.', 'No video found', 'No video', 'none', false)],
  [/no space left|disk full/i,
    F('The disk is full. Free some space, then press Try again.', 'Disk is full', 'Disk full', 'none')],
  [/timed out|timeout|connection reset|network is unreachable|temporary failure/i,
    F('The connection dropped. Press Try again — it picks up where it stopped.', 'Connection dropped', 'No route', 'proxy', true, true)],
  [/ffmpeg/i,
    F('This step needs ffmpeg, which is not installed. Install it (brew install ffmpeg) and try again.', 'ffmpeg is missing', 'ffmpeg', 'none', false)],
]

export function failure(msg: string): Failure {
  const hit = EXPLAIN.find(([re]) => re.test(msg || ''))
  return hit ? hit[1] : F(msg || 'Something went wrong.', "Couldn't save", 'Failed', 'none')
}

export function explain(msg: string): string {
  return msg ? failure(msg).text : ''
}

// ---- names and places
/** "[Youtube] some-slug_here" or a bare link, as words. */
export function cleanTitle(t: string): string {
  let s = t.replace(/^\[[^\]]+\]\s*/, '')
  if (/^https?:\/\//.test(s)) {
    try {
      const u = new URL(s)
      const leaf = u.pathname.split('/').filter(Boolean).pop()
      const words = leaf ? decodeURIComponent(leaf).replace(/\.[a-z0-9]{2,4}$/i, '').replace(/[-_+]+/g, ' ').trim() : ''
      return [u.hostname.replace(/^www\./, ''), words].filter(Boolean).join(' · ')
    } catch {
      return s
    }
  }
  // A slug with no spaces at all is a URL fragment, not a title.
  if (!/\s/.test(s) && /[-_]/.test(s)) s = s.replace(/[-_]+/g, ' ')
  return s
}

export function site(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}

const PRESET: Record<string, string> = {
  best: 'Best', '1080p': '1080p', '720p': '720p', '480p': '480p', smallest: 'Smallest', audio: 'Audio',
}
export const qualityLabel = (fmt: string) => PRESET[fmt] ?? '—'

/** "Today, 2:31 PM", "Yesterday", "Tuesday", "Oct 5". */
export function when(ts: number, withTime = false): string {
  if (!ts) return '—'
  const d = new Date(ts * 1000)
  const days = Math.floor((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5)
  const day =
    days <= 0 ? 'Today' : days === 1 ? 'Yesterday'
    : days < 7 ? d.toLocaleDateString(undefined, { weekday: 'long' })
    : d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
  return withTime ? `${day}, ${d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })}` : day
}

export function hueOf(url: string): number {
  let h = 0
  for (const c of url) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return h % 360
}
export const swatch = (url: string) => {
  const h = hueOf(url)
  return `linear-gradient(180deg,hsl(${h} 30% 38%),hsl(${h} 30% 16%))`
}
