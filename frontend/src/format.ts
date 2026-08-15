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
// and, where there is one, which control fixes it. The raw text is kept on the
// element's title so nothing is actually hidden.
const EXPLAIN: [RegExp, string][] = [
  [
    /DRM|drm-protected/i,
    'This video is encrypted (DRM). vidgrab does not break DRM, so it cannot be saved.',
  ],
  [
    /sign in|login required|private video|members-only|account/i,
    'This needs an account. Under Advanced, set “Sign in as me, using cookies from” to the browser you watch it in.',
  ],
  [
    /403|forbidden/i,
    'The site refused the download. Cookies from your browser, under Advanced, usually fix this.',
  ],
  [/404|not found|no longer available|removed/i, 'That video is gone — the link is dead.'],
  [
    /not available in your country|geo.?restrict|geo.?block/i,
    'Blocked in your region. A proxy under Advanced may get around it.',
  ],
  [
    /unsupported url|no video|unable to extract/i,
    'vidgrab could not find a video on that page. Try the link to the video itself rather than the page around it.',
  ],
  [/no space left|disk full/i, 'The disk is full. Free some space, then press Try again.'],
  [
    /timed out|timeout|connection reset|network is unreachable|temporary failure/i,
    'The connection dropped. Press Try again — it picks up where it stopped.',
  ],
  [
    /ffmpeg/i,
    'This step needs ffmpeg, which is not installed. Install it (brew install ffmpeg) and try again.',
  ],
]

export function explain(msg: string): string {
  if (!msg) return ''
  const hit = EXPLAIN.find(([re]) => re.test(msg))
  return hit ? hit[1] : msg
}
