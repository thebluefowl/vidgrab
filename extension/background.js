import { classify, dirOf, normalizeUrl, parseDash, parseHls, describe, rank } from './detect.js'

const VIDGRAB = 'http://127.0.0.1:8719/'
const WATCH_MS = 10 * 60 * 1000
const GRACE_MS = 4000 // after the first good candidate, wait for a master or a better one
const MAX_STREAMS = 30

// Per-tab state lives in storage.session (browser memory only): tabs[id] = {streams, segs, videos, watch}.
// Writes go through one queue so concurrent events cannot overwrite each other.
let chain = Promise.resolve()
function mutate(fn) {
  const run = chain.then(async () => {
    const { tabs = {} } = await chrome.storage.session.get('tabs')
    const result = await fn(tabs)
    await chrome.storage.session.set({ tabs })
    return result
  })
  chain = run.catch(() => {})
  return run
}
const tabOf = (tabs, id) => (tabs[id] ||= { streams: {}, segs: [], videos: {}, watch: null })
const snapshot = async () => (await chrome.storage.session.get('tabs')).tabs || {}
const liveVideos = (t, now) => Object.values(t.videos).filter((f) => now - f.at < 10000).flatMap((f) => f.list)

async function cookiesFor(urls) {
  const seen = new Map()
  for (const url of urls) {
    for (const c of await chrome.cookies.getAll({ url })) {
      seen.set(`${c.domain}|${c.path}|${c.name}`, {
        domain: c.domain, path: c.path, secure: c.secure, httpOnly: c.httpOnly,
        hostOnly: c.hostOnly, expirationDate: c.expirationDate, name: c.name, value: c.value,
      })
    }
  }
  return [...seen.values()]
}

async function claim(code) {
  try {
    const res = await fetch(`${VIDGRAB}api/pair-claim`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }),
    })
    const body = await res.json().catch(() => ({}))
    if (!res.ok || !body.token) return { ok: false, error: body.error || res.statusText }
    await chrome.storage.local.set({ token: body.token })
    return { ok: true }
  } catch (e) {
    return { ok: false, error: e.message }
  }
}

// Read a manifest (the browser attaches the tab's cookies) so we know its duration, size and DRM.
async function readManifest(tabId, key, url, dash) {
  const get = async (u) => {
    const r = await fetch(u, { credentials: 'include' })
    return r.ok ? (await r.text()).slice(0, 2e6) : ''
  }
  let info = null
  let children = []
  try {
    const text = await get(url)
    info = dash ? parseDash(text) : parseHls(text, url)
    if (info?.kind === 'master') {
      const best = [...info.variants].sort((a, b) => b.height - a.height || b.bandwidth - a.bandwidth)[0]
      children = info.variants.map((v) => v.url)
      const media = best && parseHls(await get(best.url), best.url)
      if (media) Object.assign(info, { duration: media.duration, live: media.live, drm: info.drm || media.drm })
    }
  } catch {
    // Blocked or expired: the stream stays listed, just without details.
  }
  await mutate((tabs) => {
    const s = tabs[tabId]?.streams[key]
    if (!s) return
    s.info = info ? 'done' : 'failed'
    if (!info) return
    Object.assign(s, { height: info.maxHeight, duration: info.duration, live: !!info.live, drm: info.drm, audioOnly: info.audioOnly })
    s.children = children.map(normalizeUrl)
    s.dirs = [...new Set([...s.dirs, ...children.map(dirOf)])]
  })
}

async function ingest(d) {
  const h = (n) => (d.responseHeaders || []).find((x) => x.name.toLowerCase() === n)?.value || ''
  const c = classify({ url: d.url, status: d.statusCode, contentType: h('content-type'),
    contentLength: h('content-length'), contentRange: h('content-range') })
  if (!c.kind) return
  const now = Date.now()
  const load = await mutate((tabs) => {
    const t = tabOf(tabs, d.tabId)
    if (c.kind === 'segment') {
      t.segs = [...t.segs, { dir: dirOf(d.url), at: now }].slice(-60)
      return null
    }
    const key = normalizeUrl(d.url)
    let s = t.streams[key]
    if (!s) {
      const old = Object.values(t.streams).sort((a, b) => a.firstAt - b.firstAt)
      if (old.length >= MAX_STREAMS) delete t.streams[old[0].key]
      s = t.streams[key] = { key, url: d.url, kind: c.kind === 'file' ? 'file' : c.dash ? 'dash' : 'hls',
        size: 0, hits: 0, lastAt: 0, firstAt: now, frames: [], dirs: [dirOf(d.url)], children: [],
        info: c.kind === 'manifest' ? 'pending' : 'none' }
    }
    s.url = d.url // the newest URL has the freshest token
    s.hits++
    s.lastAt = now
    s.size = Math.max(s.size, c.size)
    if (!s.frames.includes(d.frameId)) s.frames.push(d.frameId)
    if (s.info !== 'pending') return null
    s.info = 'loading'
    return { key, url: d.url, dash: s.kind === 'dash' }
  })
  if (load) await readManifest(d.tabId, load.key, load.url, load.dash)
  evaluate(d.tabId)
}

function ranked(t) {
  const now = Date.now()
  return rank(Object.values(t.streams), liveVideos(t, now), t.segs, now)
}

// For an auto-capture watch: send the main video once it has held up for GRACE_MS.
async function evaluate(tabId) {
  const t = (await snapshot())[tabId]
  const w = t?.watch
  if (!w) return
  if (Date.now() > w.until) return mutate((tabs) => { if (tabs[tabId]) tabs[tabId].watch = null })
  const top = ranked(t).find((r) => r.main)
  if (!top) return
  if (!w.firstAt) {
    await mutate((tabs) => { if (tabs[tabId]?.watch) tabs[tabId].watch.firstAt = Date.now() })
    setTimeout(() => evaluate(tabId), GRACE_MS + 100) // later traffic also re-checks if the worker slept
    return
  }
  if (Date.now() - w.firstAt >= GRACE_MS) finish(tabId, top.s.url)
}

async function finish(tabId, mediaUrl) {
  const ticket = await mutate((tabs) => {
    const w = tabs[tabId]?.watch
    if (tabs[tabId]) tabs[tabId].watch = null // one send per watch, even if it fails
    return w?.ticket
  })
  if (!ticket) return
  const { token } = await chrome.storage.local.get('token')
  const tab = await chrome.tabs.get(tabId).catch(() => null)
  if (!token || !tab) return
  const page = tab.url || ''
  try {
    await fetch(`${VIDGRAB}api/enqueue`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Vidgrab-Token': token },
      body: JSON.stringify({
        url: mediaUrl, page_url: page, referer: page, user_agent: navigator.userAgent,
        title: tab.title || '', capture: ticket,
        cookies: await cookiesFor([...new Set([mediaUrl, page].filter(Boolean))]),
      }),
    })
  } catch {
    // vidgrab not running; the watch is spent, the user can press Open again.
  }
}

chrome.webRequest.onHeadersReceived.addListener((d) => {
  if (d.tabId >= 0) ingest(d)
}, { urls: ['<all_urls>'], types: ['media', 'xmlhttprequest', 'other'] }, ['responseHeaders'])

chrome.tabs.onUpdated.addListener((tabId, info) => {
  // A new top-level page (not a #hash change) starts a fresh list; a pending watch survives it.
  if (info.status === 'loading' && info.url) {
    mutate((tabs) => {
      if (tabs[tabId]) Object.assign(tabs[tabId], { streams: {}, segs: [], videos: {} })
    })
  }
})
chrome.tabs.onRemoved.addListener((tabId) => mutate((tabs) => { delete tabs[tabId] }))

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (msg?.type === 'analyze' && !sender.tab) {
    snapshot().then((tabs) => reply(tabs[msg.tabId] ? ranked(tabs[msg.tabId]).map(describe) : []))
    return true
  }
  if (msg?.type === 'pair' && msg.code && sender.tab && sender.url?.startsWith(VIDGRAB + 'pair')) {
    claim(msg.code).then(reply)
    return true
  }
  const id = sender.tab?.id
  if (!(id >= 0)) return
  if (msg?.type === 'videos') {
    mutate((tabs) => { tabOf(tabs, id).videos[sender.frameId] = { at: Date.now(), list: msg.list || [] } })
      .then(() => evaluate(id))
  } else if (msg?.type === 'capture' && msg.ticket) {
    mutate((tabs) => { tabOf(tabs, id).watch = { ticket: msg.ticket, until: Date.now() + WATCH_MS, firstAt: 0 } }).then(() => evaluate(id))
  }
})
