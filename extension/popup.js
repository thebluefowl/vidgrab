import { normalizeUrl } from './detect.js'

const VIDGRAB = 'http://127.0.0.1:8719/'
const $ = (s) => document.querySelector(s)
const pair = $('#pair')
const tokenForm = $('#token-form')
const state = $('#state')
const message = $('#message')
const list = $('#candidates')
const sendBtn = $('#send')
let activeTab = null
let candidates = []
let selected = 0

function showMessage(text, error = false) {
  message.textContent = text
  message.classList.toggle('err', error)
  message.hidden = !text
}

function labelFor(url) {
  try { const u = new URL(url); return u.hostname + (u.pathname === '/' ? '' : u.pathname) } catch { return url }
}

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

function showPair() {
  pair.hidden = false
  list.replaceChildren()
  showMessage('')
  sendBtn.disabled = true
  state.replaceChildren('Not connected')
}

function mark(i) {
  selected = Math.max(0, Math.min(candidates.length - 1, i))
  ;[...list.querySelectorAll('.candidate')].forEach((row, n) => row.classList.toggle('sel', n === selected))
  list.querySelectorAll('.candidate')[selected]?.scrollIntoView({ block: 'nearest' })
  sendBtn.disabled = !candidates[selected] || candidates[selected].drm
}

async function send(candidate) {
  if (!candidate || candidate.drm) return
  const { token } = await chrome.storage.local.get('token')
  if (!token) return showPair()
  const page = activeTab?.url || ''
  try {
    const res = await fetch(`${VIDGRAB}api/enqueue`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Vidgrab-Token': token },
      body: JSON.stringify({
        url: candidate.url, page_url: page, referer: page, user_agent: navigator.userAgent,
        title: activeTab?.title || '',
        cookies: await cookiesFor([...new Set([candidate.url, page].filter(Boolean))]),
      }),
    })
    if (res.status === 403) {
      await chrome.storage.local.remove('token')
      return showPair()
    }
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText)
    state.replaceChildren('Sent')
  } catch (error) {
    showMessage(`Could not reach vidgrab: ${error.message}. Is it running?`, true)
  }
}

function subline(c) {
  if (c.main) return ['Main video', c.type, c.res, c.duration, c.size].filter(Boolean).join(' · ')
  return [c.reasons?.[0] || c.kind, c.type, c.res, c.duration, c.size].filter(Boolean).join(' · ')
}

function render() {
  list.replaceChildren()
  if (!candidates.length) return showMessage('No video found yet. Press play, then Rescan, or send the page.')
  showMessage('')
  candidates.forEach((c, i) => {
    if (i === 1 && candidates[0].main) {
      const h = document.createElement('div')
      h.className = 'message'
      h.textContent = 'Other streams'
      list.append(h)
    }
    const row = document.createElement('div')
    row.className = 'candidate'
    row.setAttribute('role', 'option')
    row.innerHTML = '<span class="n"></span><div class="candidate-info"><div class="candidate-url"></div><div class="candidate-kind"></div></div>'
    row.querySelector('.n').textContent = String(i + 1).padStart(2, '0')
    const url = row.querySelector('.candidate-url')
    url.textContent = labelFor(c.url)
    url.title = c.url
    row.querySelector('.candidate-kind').textContent = subline(c)
    row.addEventListener('click', () => mark(i))
    row.addEventListener('dblclick', () => send(c))
    list.append(row)
  })
  mark(0)
}

async function scan() {
  pair.hidden = true
  state.replaceChildren('Scanning…')
  showMessage('')
  list.replaceChildren()
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
    activeTab = tab
    if (!tab?.id || !/^https?:$/.test(new URL(tab.url || '').protocol)) throw new Error('This page cannot be scanned.')
    const { token } = await chrome.storage.local.get('token')
    // What the worker saw on the network, best first; then what the DOM shows in every frame.
    const seen = (await chrome.runtime.sendMessage({ type: 'analyze', tabId: tab.id })) || []
    const dom = (await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, files: ['content.js'] }))
      .flatMap((r) => r.result || [])
    candidates = seen.slice()
    const have = new Set(candidates.map((c) => normalizeUrl(c.url)))
    for (const d of [...dom, { url: tab.url, kind: 'Page' }]) {
      if (!have.has(normalizeUrl(d.url))) { have.add(normalizeUrl(d.url)); candidates.push({ ...d, kind: d.kind === 'Page' ? 'Page' : 'Found on page' }) }
    }
    state.replaceChildren()
    if (token) {
      const dot = document.createElement('i')
      dot.className = 'dot'
      state.append(dot, 'Connected')
    } else {
      showPair()
    }
    if (token) render()
  } catch (error) {
    state.replaceChildren('Unavailable')
    showMessage(error.message || 'Could not inspect this page.', true)
  }
}

$('#show-token').addEventListener('click', () => { tokenForm.hidden = false; $('#token').focus() })
tokenForm.addEventListener('submit', async (e) => {
  e.preventDefault()
  const token = $('#token').value.trim()
  if (!token) return
  await chrome.storage.local.set({ token })
  scan()
})
sendBtn.addEventListener('click', () => send(candidates[selected]))
document.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT') return
  if (e.key === 'ArrowDown') { mark(selected + 1); e.preventDefault() }
  else if (e.key === 'ArrowUp') { mark(selected - 1); e.preventDefault() }
  else if (e.key === 'Enter') send(candidates[selected])
  else if (e.key === 'r' || e.key === 'R') scan()
})
$('#rescan').addEventListener('click', scan)
$('#open-page').addEventListener('click', () => activeTab?.url && send({ url: activeTab.url }))
scan()
