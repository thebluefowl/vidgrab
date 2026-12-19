import type { AppSettings, Engine, Job, Probe, Settings, UpdateResult } from './types'

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch(
      path,
      body
        ? {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
          }
        : undefined,
    )
  } catch {
    // fetch only rejects when the request never got an answer, which here means
    // the engine behind the window is gone.
    throw new Error('Lost the connection to vidgrab. Reopen the app and try again.')
  }
  const j = await r.json().catch(() => ({ error: 'vidgrab sent something unreadable.' }))
  if (!r.ok) throw new Error(j.error || `${r.status} ${r.statusText}`)
  return j as T
}

/** Drops empty strings, which the server reads as "leave at the default". */
function payload(settings: Settings, urls: string[]) {
  const out: Record<string, unknown> = { ...settings }
  for (const k of Object.keys(out)) if (out[k] === '') delete out[k]
  out.urls = urls
  return out
}

export const api = {
  engine: () => call<Engine>('/api/engine'),
  jobs: () => call<{ jobs: Job[] }>('/api/jobs').then((r) => r.jobs),

  probe: (settings: Settings, urls: string[]) =>
    call<Probe>('/api/probe', { ...payload(settings, urls), url: urls[0] }),

  download: (settings: Settings, urls: string[]) =>
    call<{ ids: string[] }>('/api/download', payload(settings, urls)),

  cancel: (id: string) => call<{ ok: boolean }>('/api/cancel', { id }),
  /** Retries with the current sign-in and proxy, which may have changed since. */
  retry: (id: string, fixes: { cookies_from_browser?: string; proxy?: string } = {}) =>
    call<{ id: string }>('/api/retry', { id, ...fixes }),
  openPage: (id: string, browser: string) => call<{ ok: boolean; browser: string; ticket: string }>('/api/open-page', { id, browser }),
  pairStart: (browser: string) => call<{ code: string; url: string; browser: string }>('/api/pair-start', { browser }),
  open: (id: string) => call<{ ok: boolean }>('/api/open', { id }),
  reveal: (id: string) => call<{ ok: boolean }>('/api/reveal', { id }),
  remove: (id: string) => call<{ ok: boolean }>('/api/remove', { id }),
  clear: () => call<{ removed: number }>('/api/clear', {}),

  settings: () => call<AppSettings>('/api/settings'),
  // Reaches PyPI, so it is slower than everything else here.
  updateEngine: () => call<UpdateResult>('/api/update-engine', {}),
  saveSettings: (patch: Partial<AppSettings>) => call<AppSettings>('/api/settings', patch),

  watch: (opts: { enabled?: boolean; notify?: boolean; opts?: Settings }) =>
    call<{ watching: boolean; notify: boolean; clipboard: boolean }>('/api/watch', {
      ...opts,
      opts: opts.opts ? payload(opts.opts, []) : undefined,
    }),
}

/**
 * The native folder picker, which only exists inside the app window. pywebview
 * injects this object; the browser UI has no such thing.
 */
export function nativeFolderPicker(): ((current: string) => Promise<string>) | null {
  const w = window as unknown as {
    pywebview?: { api?: { choose_folder?: (c: string) => Promise<string> } }
  }
  const fn = w.pywebview?.api?.choose_folder
  return fn ? (current: string) => fn(current) : null
}
