<script setup lang="ts">
import { watchEffect, computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import AlertBar from './components/AlertBar.vue'
import DropZone from './components/DropZone.vue'
import Detail from './components/Detail.vue'
import JobRow from './components/JobRow.vue'
import ProbeResult from './components/ProbeResult.vue'
import SettingsPanels from './components/SettingsPanels.vue'
import SettingsPage from './components/SettingsPage.vue'
import Icon from './components/Icon.vue'
import SpeedView from './components/SpeedView.vue'
import QualityPicker from './components/QualityPicker.vue'
import { api, nativeFolderPicker } from './api'
import { installGlobalErrorHandlers, useAlert } from './composables/useAlert'
import { useJobs } from './composables/useJobs'
import { failure, isLive, shortenHome } from './format'
import type { AppSettings, Engine, Probe, Settings } from './types'

// The desktop window loads the page with ?app=1: the content runs under a
// transparent title bar there, and the masthead has to leave room for it.
if (new URLSearchParams(location.search).get('app') === '1') {
  document.documentElement.classList.add('app-window')
}

const { message, fail, clear } = useAlert()
installGlobalErrorHandlers()

const { jobs, live: running, connected, speed, refresh, HISTORY_MS } = useJobs()

// A job that just ended stays where it was for a few seconds, showing its
// result in place, before moving to Finished. Without this the tile and the
// whole Saving section vanish in one frame and the page jumps.
const HOLD_MS = 3000
const held = ref(new Set<string>())
watch(running, (now, before) => {
  for (const j of before ?? []) {
    if (now.some((n) => n.id === j.id)) continue
    held.value = new Set(held.value).add(j.id)
    setTimeout(() => {
      const next = new Set(held.value)
      next.delete(j.id)
      held.value = next
    }, HOLD_MS)
  }
})
const liveJobs = computed(() => jobs.value.filter((j) => isLive(j.status) || held.value.has(j.id)))
const isBad = (s: string) => s === 'error' || s === 'cancelled'
// One list: saving first, then what needs attention, then saved; newest first
// within the last two so what you just did is on top.
const failed = computed(() => jobs.value.filter((j) => isBad(j.status) && !held.value.has(j.id)).reverse())
const saved = computed(() => jobs.value.filter((j) => j.status === 'done' && !held.value.has(j.id)).reverse())
const list = computed(() => [...liveJobs.value, ...failed.value, ...saved.value])

const selectedId = ref('')
const selected = computed(() => list.value.find((j) => j.id === selectedId.value) ?? null)
// The speed view stands in for any job that is still going.
const showJob = computed(() => (selected.value && !isLive(selected.value.status) ? selected.value : null))
const selFailure = computed(() =>
  selected.value?.status === 'error' ? failure(selected.value.error) : null,
)

const narrow = ref(false)
const detailOpen = ref(false)
function select(id: string) {
  selectedId.value = id
  detailOpen.value = true
}
const settings = reactive<Settings>({
  fmt: 'best',
  out_dir: '',
  template: '',
  layout: 'flat',
  section: '',
  remux: '',
  audio_only: false,
  subtitles: false,
  embed_subs: false,
  thumbnail: false,
  sponsorblock: false,
  playlist: false,
  split_chapters: false,
  live_from_start: false,
  live_duration: '',
  cookies_from_browser: '',
  referer: '',
  proxy: '',
  rate_limit: '',
  connections: '',
  downloader: 'auto',
})

const urlsText = ref('')
const urls = computed(() =>
  urlsText.value
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean),
)

// One disclosure for every per-download option. App-level preferences are not
// here at all — they live behind the gear.
const optionsOpen = ref(false)
const probing = ref(false)
const saving = ref(false)
const probe = ref<Probe | null>(null)

// A format_id pinned from the link-check table overrides the quality menu.
const pinned = ref('')
const pinnedLabel = ref('')
// Once the user picks a quality by hand, the default from settings stops
// overriding it for the rest of the session.
const touchedQuality = ref(false)

const engine = ref<Engine | null>(null)
const whereTo = ref('~/Downloads/vidgrab')

// The settings page replaces the window below the title bar.
const settingsOpen = ref(false)
const settingsSection = ref('')
function openSettings(section = '') {
  optionsOpen.value = false
  settingsSection.value = section
  settingsOpen.value = true
}
const app = ref<AppSettings>({
  theme: 'auto',
  out_dir: '',
  quality: 'best',
  notify: true,
  watch_clipboard: false,
  workers: 3,
  resume_on_launch: true,
  resolved_out_dir: '',
  clipboard: false,
})

// Appearance: the page reads data-theme; the native title bar is told the
// effective mode so it matches ("auto" resolves against the system setting).
const prefersLight = window.matchMedia('(prefers-color-scheme: light)')
const systemLight = ref(prefersLight.matches)
prefersLight.addEventListener('change', (e) => (systemLight.value = e.matches))
// pywebview's bridge arrives after the page starts; re-send the mode then.
const bridgeReady = ref(false)
window.addEventListener('pywebviewready', () => (bridgeReady.value = true))
watchEffect(() => {
  void bridgeReady.value
  const t = app.value.theme
  document.documentElement.dataset.theme = t
  const mode = t === 'auto' ? (systemLight.value ? 'light' : 'dark') : t
  const w = window as unknown as { pywebview?: { api?: { set_theme?: (m: string) => void } } }
  w.pywebview?.api?.set_theme?.(mode)
})

function adoptSettings(s: AppSettings) {
  app.value = s
  whereTo.value = shortenHome(s.resolved_out_dir)
  // Only steer the picker when the user has not chosen something else already.
  if (!pinned.value && !touchedQuality.value) settings.fmt = s.quality
}

async function saveSettings(patch: Partial<AppSettings>) {
  try {
    adoptSettings(await api.saveSettings(patch))
    clear()
  } catch (e) {
    fail((e as Error).message)
    // Put the page back in step with what the server actually kept.
    try {
      adoptSettings(await api.settings())
    } catch {
      /* the error bar already says the connection is gone */
    }
  }
}

const chooseFolder = nativeFolderPicker()

/** What actually gets sent: a pinned exact format beats the menu preset. */
const effective = computed<Settings>(() => ({
  ...settings,
  fmt: pinned.value || settings.fmt,
}))

// Only worth saying when something is wrong; the Saving section says the rest.
const statusText = computed(() => (connected.value ? '' : 'Not connected to vidgrab'))



function unpin() {
  pinned.value = ''
  pinnedLabel.value = ''
}

function onPick(formatId: string, label: string) {
  if (pinned.value === formatId) return unpin()
  pinned.value = formatId
  pinnedLabel.value = label
}

async function checkLink() {
  if (!urls.value.length) return fail('Paste a link first.')
  clear()
  probing.value = true
  probe.value = null
  try {
    probe.value = await api.probe(effective.value, urls.value)
  } catch (e) {
    fail((e as Error).message)
  } finally {
    probing.value = false
  }
}

async function save() {
  if (!urls.value.length) return fail('Paste a link first.')
  saving.value = true
  try {
    await api.download(effective.value, urls.value)
    clear()
    urlsText.value = ''
    probe.value = null
    unpin()
  } catch (e) {
    fail((e as Error).message)
  } finally {
    saving.value = false
    refresh()
  }
}

/** Every row button does the same dance: call, surface failures, refresh. */
async function act<T>(fn: () => Promise<T>): Promise<T | undefined> {
  try {
    const r = await fn()
    clear()
    return r
  } catch (e) {
    fail((e as Error).message)
    return undefined
  } finally {
    refresh()
  }
}

function onDropped(found: string[]) {
  const have = new Set(urls.value)
  const add = found.filter((u) => !have.has(u))
  clear()
  if (!add.length) return
  urlsText.value = [...urls.value, ...add].join('\n')
}

async function pickFolder() {
  if (!chooseFolder) return
  try {
    const picked = await chooseFolder(settings.out_dir)
    if (!picked) return
    settings.out_dir = picked
    whereTo.value = shortenHome(picked)
    clear()
  } catch (e) {
    fail((e as Error).message || 'Could not open the folder picker.')
  }
}

// A copied link should save exactly the way a pasted one would, so the watcher's
// download settings are kept in step with the form — but only while it is on.
watch(
  () => ({ ...effective.value }),
  async () => {
    if (!app.value.watch_clipboard) return
    try {
      await api.watch({ opts: effective.value })
    } catch (e) {
      fail((e as Error).message)
    }
  },
  { deep: true },
)

const engineLine = computed(() => {
  const e = engine.value
  if (!e) return 'engine unavailable'
  return (
    `yt-dlp ${e.yt_dlp} · python ${e.python}` +
    (e.ffmpeg ? '' : ' · ffmpeg missing, quality is limited') +
    (e.aria2c ? ' · aria2c ready' : '')
  )
})

// ---- deleting, retrying, selecting
function neighbour(id: string): string {
  const i = list.value.findIndex((j) => j.id === id)
  return list.value[i + 1]?.id ?? list.value[i - 1]?.id ?? ''
}
async function remove(id: string) {
  const next = neighbour(id)
  await act(() => api.remove(id))
  if (selectedId.value === id) selectedId.value = next
  if (!next) detailOpen.value = false
}
async function retry(id: string) {
  const fixes: { cookies_from_browser?: string; proxy?: string } = {}
  if (settings.cookies_from_browser) fixes.cookies_from_browser = settings.cookies_from_browser
  if (settings.proxy) fixes.proxy = settings.proxy
  const r = await act(() => api.retry(id, fixes))
  // Follow the job: the retry replaces it in the list under a new id.
  if (r) selectedId.value = r.id
  openedIn.value = ''
}

// "Open in Chrome": the user gets past the site's check in their own browser,
// and vidgrab borrows that browser's cookies on the next try.
const openedIn = ref('')
const BROWSER_NAMES: Record<string, string> = {
  chrome: 'Chrome', brave: 'Brave', edge: 'Edge', firefox: 'Firefox', safari: 'Safari',
  chromium: 'Chromium', opera: 'Opera', vivaldi: 'Vivaldi',
}
const browser = computed(() => settings.cookies_from_browser || app.value.browsers?.[0] || 'chrome')
const browserName = computed(() => BROWSER_NAMES[browser.value] ?? browser.value)
async function openInBrowser(id: string) {
  const r = await act(() => api.openPage(id, browser.value))
  if (!r) return
  // The server may have fallen back to another installed browser; borrow that one's cookies.
  if (r.browser) settings.cookies_from_browser = r.browser
  openedIn.value = id
}
// The extension replaces the failed job with a new one; follow it.
watch(jobs, (all) => {
  const id = openedIn.value
  if (!id || all.some((j) => j.id === id)) return
  const next = all.find((j) => j.replaces === id)
  if (!next) return
  if (selectedId.value === id) selectedId.value = next.id
  openedIn.value = ''
})
function clearFailed() {
  const ids = failed.value.map((j) => j.id)
  return act(() => Promise.all(ids.map((id) => api.remove(id))))
}
const stopAll = () => act(() => Promise.all(running.value.map((j) => api.cancel(j.id))))
const lastId = computed(() => list.value[0]?.id ?? '')

function fix() {
  if (!selFailure.value || selFailure.value.fix === 'none') return
  if (selFailure.value.fix === 'cookies' && selectedId.value) openInBrowser(selectedId.value)
  else openSettings('network')
}

const linkEl = ref<HTMLTextAreaElement | null>(null)
const focusLink = () => linkEl.value?.focus()

function move(by: number) {
  const i = list.value.findIndex((j) => j.id === selectedId.value)
  const j = list.value[Math.min(list.value.length - 1, Math.max(0, i < 0 && by < 0 ? 0 : i + by))]
  if (!j) return
  selectedId.value = j.id
  nextTick(() =>
    {
      // Scroll only the list: scrollIntoView would also scroll the window itself.
      const row = document.querySelector<HTMLElement>(`[data-id="${j.id}"]`)
      const box = row?.closest<HTMLElement>('.rows')
      if (!row || !box) return
      const r = row.getBoundingClientRect()
      const b = box.getBoundingClientRect()
      if (r.top < b.top) box.scrollTop -= b.top - r.top
      else if (r.bottom > b.bottom) box.scrollTop += r.bottom - b.bottom
    },
  )
}

function onKey(e: KeyboardEvent) {
  if (settingsOpen.value) {
    if (e.key === 'Escape' || (e.metaKey && e.key === '[') || (e.metaKey && e.key === ',')) {
      e.preventDefault()
      settingsOpen.value = false
    }
    return
  }
  const t = e.target as HTMLElement
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)
  const sel = selected.value
  if (e.metaKey && !e.ctrlKey && !e.altKey) {
    const k = e.key.toLowerCase()
    if (k === 's') save()
    else if (k === 'l') focusLink()
    else if (k === 'e') optionsOpen.value = !optionsOpen.value
    else if (k === ',') openSettings()
    else if (k === 'r' && sel && isBad(sel.status) && (selFailure.value?.retry ?? true)) retry(sel.id)
    else if (k === 'k' && selFailure.value && selFailure.value.fix !== 'none') fix()
    else return
    e.preventDefault()
    return
  }
  if (e.key === 'Escape') {
    if (optionsOpen.value) optionsOpen.value = false
    else if (probe.value) probe.value = null
    else if (detailOpen.value) detailOpen.value = false
    return
  }
  if (typing || t.closest('.picker')) return
  if ((e.key === 'Backspace' || e.key === 'Delete') && sel) {
    e.preventDefault()
    // A running download stops first (it stays listed as Stopped); a finished one is removed.
    if (isLive(sel.status)) act(() => api.cancel(sel.id))
    else remove(sel.id)
  } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    move(e.key === 'ArrowDown' ? 1 : -1)
  }
}
let mq: MediaQueryList | null = null
const onMq = () => (narrow.value = !!mq?.matches)
onMounted(() => {
  addEventListener('keydown', onKey)
  mq = matchMedia('(max-width: 900px)')
  onMq()
  mq.addEventListener('change', onMq)
})
onUnmounted(() => {
  removeEventListener('keydown', onKey)
  mq?.removeEventListener('change', onMq)
})

onMounted(async () => {
  try {
    const e = await api.engine()
    engine.value = e
    adoptSettings(e.settings)
  } catch (e) {
    fail(`Could not read the engine status: ${(e as Error).message}`)
  }

  // ?url= handoff, for a Shortcut or share sheet pointed at the browser UI.
  const q = new URLSearchParams(location.search)
  const handoff = q.get('url')
  if (!handoff) return
  const handoffReferer = q.get('referer')
  if (handoffReferer) settings.referer = handoffReferer
  urlsText.value = handoff
  history.replaceState({}, '', location.pathname)
  if (q.get('auto') === '1') save()
})
</script>

<template>
  <DropZone @links="onDropped" @empty="fail(`That didn't have a link in it.`)" />

  <div class="win">
    <header v-if="settingsOpen" class="bar pywebview-drag-region">
      <button class="txt back" @click="settingsOpen = false"><span aria-hidden="true">‹</span>&nbsp;Downloads<kbd>esc</kbd></button>
      <span class="app pywebview-drag-region">Settings</span>
    </header>
    <header v-else class="bar pywebview-drag-region">
      <span class="app pywebview-drag-region">vidgrab</span>
      <label class="link" :class="{ filled: urlsText }">
        <textarea
          ref="linkEl"
          v-model="urlsText"
          rows="1"
          aria-label="Video links, one per line"
          placeholder="Paste a video link"
          spellcheck="false"
          @keydown.enter.exact.prevent="save"
          @keydown.enter.meta.prevent="save"
          @keydown.enter.ctrl.prevent="save"
        />
        <span v-if="urls.length > 1" class="k count">{{ urls.length }} links</span>
        <kbd v-if="!urlsText" class="k">⌘V</kbd>
        <button v-else type="button" class="check" :disabled="probing" @click.prevent="checkLink">
          {{ probing ? 'Reading…' : 'Check' }}
        </button>
      </label>
      <QualityPicker
        :model-value="settings.fmt"
        :pinned="pinned"
        :pinned-label="pinnedLabel"
        @update:model-value="settings.fmt = $event; touchedQuality = true"
        @unpin="unpin"
      />
      <button
        class="lv"
        :aria-expanded="optionsOpen"
        aria-controls="options"
        @click="optionsOpen = !optionsOpen"
      >Options<span>⌘E</span></button>
      <button class="save" :disabled="saving" @click="save">Save<kbd>⌘S</kbd></button>
      <button class="gear" aria-label="Settings" title="Settings ⌘," @click="openSettings()"><Icon name="gear" :size="18" /></button>
    </header>

    <div v-if="!settingsOpen" class="layer">
      <div id="options">
        <SettingsPanels
          v-model="settings"
          :open="optionsOpen"
          :default-dir="whereTo"
          :can-choose="!!chooseFolder"
          @choose-folder="pickFolder"
        />
      </div>
      <div v-if="probing" class="popover hint">Reading the link…</div>
      <div v-else-if="probe" class="popover">
        <ProbeResult :probe="probe" :pinned="pinned" @pick="onPick" />
      </div>
    </div>

    <AlertBar :message="message" @dismiss="clear" />
    <p v-if="statusText" class="status off" aria-live="polite"><i aria-hidden="true" />{{ statusText }}</p>
    <p v-if="engine && !engine.ffmpeg" class="notice">
      ffmpeg isn't installed, so videos save at the best single-file quality and audio
      conversion is off. Install it with <code>brew install ffmpeg</code>.
    </p>

    <SettingsPage
      v-if="settingsOpen"
      v-model:download="settings"
      :section="settingsSection"
      :settings="app"
      :engine="engine?.engine ?? null"
      :engine-line="engineLine"
      :choose-folder="chooseFolder"
      @save="saveSettings"
      @failed="fail"
    />

    <main v-else class="body" :class="{ narrow }">
      <section v-show="!narrow || detailOpen" class="pane detail" :class="{ sheet: narrow }">
        <button v-if="narrow" class="txt back" @click="detailOpen = false">Close<kbd>esc</kbd></button>
        <Detail
          v-if="showJob"
          :key="showJob.id"
          :job="showJob"
          @retry="retry(showJob.id)"
          :browser="browserName"
          :opened="openedIn === showJob.id"
          @fix="fix"
          @settings="openSettings('network')"
          @remove="remove(showJob.id)"
          @open="act(() => api.open(showJob!.id))"
          @reveal="act(() => api.reveal(showJob!.id))"
        />
        <SpeedView
          v-else
          :samples="speed"
          :window-ms="HISTORY_MS"
          :live="running"
          :can-open="!!lastId"
          :current="selected && isLive(selected.status) ? selected : null"
          @stop-one="selected && act(() => api.cancel(selected!.id))"
          @stop-all="stopAll"
          @open-folder="act(() => api.reveal(selectedId || lastId))"
        />
      </section>

      <section class="pane list">
        <div class="hd">
          <h2>Downloads</h2>
          <span v-if="list.length">
            {{ liveJobs.length }} saving · {{ failed.length }} need attention · {{ saved.length }} saved
          </span>
        </div>
        <div v-if="list.length" class="rows" role="listbox" aria-label="Downloads">
          <JobRow
            v-for="(job, i) in list"
            :key="job.id"
            :job="job"
            :index="i + 1"
            :selected="job.id === selectedId"
            @select="select(job.id)"
          />
        </div>
        <div v-else class="empty">
          <h3>Paste a link to save a video</h3>
          <p>
            Or drop one anywhere in this window. Videos are saved to
            <button v-if="chooseFolder" class="txt" @click="pickFolder">{{ whereTo }}</button>
            <code v-else>{{ whereTo }}</code>.
          </p>
        </div>
        <p class="foot">
          <button v-if="failed.length" class="txt" @click="clearFailed">Clear failed</button>
          <button v-if="failed.length + saved.length" class="txt" @click="act(() => api.clear())">
            Clear finished
          </button>
          <span class="sp" />
          <span class="tip">↑ ↓ to move · ⌫ to delete</span>
        </p>
      </section>
    </main>
  </div>
</template>
