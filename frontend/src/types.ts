// Mirrors of what vidgrab/server.py hands back. Field names are snake_case
// because they come straight off the Python dataclasses.

export type JobStatus =
  | 'queued'
  | 'probing'
  | 'downloading'
  | 'processing'
  | 'done'
  | 'error'
  | 'cancelled'

export interface Job {
  id: string
  url: string
  title: string
  /** Remote image URL from the site, or "" when it had none. */
  thumbnail: string
  status: JobStatus
  percent: number
  speed: number
  eta: number
  downloaded: number
  total: number
  filename: string
  error: string
  started: number
  finished: number
  tries: number
  replaces?: string
  format: string
  out_dir: string
  downloader: string
  external_failed: boolean
}

export interface Format {
  format_id: string
  ext: string | null
  height: number | null
  width: number | null
  fps: number | null
  vcodec: string | null
  acodec: string | null
  abr: number | null
  tbr: number | null
  protocol: string | null
  filesize: number | null
  note: string | null
}

export interface VideoProbe {
  kind: 'video'
  url: string
  id: string
  title: string
  uploader: string | null
  duration: number | null
  thumbnail: string | null
  extractor: string
  is_live: boolean
  formats: Format[]
}

export interface PlaylistProbe {
  kind: 'playlist'
  url: string
  title: string
  count: number
  entries: { title: string; url: string; duration: number | null }[]
}

export type Probe = VideoProbe | PlaylistProbe

export type Theme = 'auto' | 'light' | 'dark'

/** App-level preferences, persisted server-side in settings.json. */
export interface AppSettings {
  /** cookies_from_browser names of the browsers installed, best first. */
  browsers?: string[]
  theme: Theme
  out_dir: string
  quality: string
  notify: boolean
  watch_clipboard: boolean
  workers: number
  resume_on_launch: boolean
  /** Derived, read-only: out_dir with the default filled in and ~ expanded. */
  resolved_out_dir: string
  /** Derived, read-only: whether this system has a clipboard tool. */
  clipboard: boolean
}

/** Which copy of yt-dlp is loaded, and where an updated one would go. */
export interface EngineStatus {
  version: string
  /** bundled = frozen into the app, updated = user-installed, environment = venv. */
  source: 'bundled' | 'updated' | 'environment' | 'missing'
  updated_version: string | null
  dir: string
}

export interface UpdateResult {
  updated: boolean
  version: string
  previous?: string
  message: string
}

export interface Engine {
  yt_dlp: string
  yt_dlp_source: string
  python: string
  ffmpeg: string
  aria2c: string
  default_dir: string
  presets: string[]
  clipboard: boolean
  watching: boolean
  notify: boolean
  settings: AppSettings
  engine: EngineStatus
}

/** The download form, one field per control. Sent as-is to the API. */
export interface Settings {
  fmt: string
  out_dir: string
  template: string
  layout: string
  section: string
  remux: string
  audio_only: boolean
  subtitles: boolean
  embed_subs: boolean
  thumbnail: boolean
  sponsorblock: boolean
  playlist: boolean
  split_chapters: boolean
  live_from_start: boolean
  live_duration: string
  cookies_from_browser: string
  referer: string
  proxy: string
  rate_limit: string
  connections: string
  downloader: string
}
