<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import AlertBar from './components/AlertBar.vue'
import Disclosure from './components/Disclosure.vue'
import DropZone from './components/DropZone.vue'
import Icon from './components/Icon.vue'
import JobCard from './components/JobCard.vue'
import ProbeResult from './components/ProbeResult.vue'
import SettingsPanels from './components/SettingsPanels.vue'
import SettingsSheet from './components/SettingsSheet.vue'
import QualityPicker from './components/QualityPicker.vue'
import { api, nativeFolderPicker } from './api'
import { installGlobalErrorHandlers, useAlert } from './composables/useAlert'
import { useJobs } from './composables/useJobs'
import { shortenHome } from './format'
import type { AppSettings, Engine, Probe, Settings } from './types'

// The desktop window loads the page with ?app=1: the content runs under a
// transparent title bar there, and the masthead has to leave room for it.
if (new URLSearchParams(location.search).get('app') === '1') {
  document.documentElement.classList.add('app-window')
}

const { message, fail, clear } = useAlert()
installGlobalErrorHandlers()

const { live, finished, connected, refresh } = useJobs()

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
  downloader: 'native',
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

const sheetOpen = ref(false)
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

// The palette is driven by a data-theme attribute; "auto" removes it and lets
// the prefers-color-scheme rules decide.
watch(
  () => app.value.theme,
  (t) => {
    if (t === 'auto') document.documentElement.removeAttribute('data-theme')
    else document.documentElement.setAttribute('data-theme', t)
  },
  { immediate: true },
)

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
    // Put the sheet back in step with what the server actually kept.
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

const saveLabel = computed(() =>
  urls.value.length > 1 ? `Save ${urls.value.length} videos` : 'Save video',
)
const lampClass = computed(() =>
  !connected.value ? 'lamp off' : live.value.length ? 'lamp busy' : 'lamp',
)
const lampText = computed(() => {
  if (!connected.value) return 'Not connected'
  if (!live.value.length) return 'Ready'
  return live.value.length === 1 ? 'Saving 1 video' : `Saving ${live.value.length} videos`
})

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
async function act(fn: () => Promise<unknown>) {
  try {
    await fn()
    clear()
  } catch (e) {
    fail((e as Error).message)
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
  urlsText.value = handoff
  history.replaceState({}, '', location.pathname)
  if (q.get('auto') === '1') save()
})
</script>

<template>
  <header>
    <div class="wordmark">vid<b>grab</b></div>
    <div class="headright">
      <div :class="lampClass"><i /><span aria-live="polite">{{ lampText }}</span></div>
      <button class="gear" title="Settings" aria-label="Settings" @click="sheetOpen = true">
        <Icon name="gear" :size="19" />
      </button>
    </div>
  </header>

  <SettingsSheet
    :open="sheetOpen"
    :settings="app"
    :engine="engine?.engine ?? null"
    :choose-folder="chooseFolder"
    @close="sheetOpen = false"
    @save="saveSettings"
    @failed="fail"
  />

  <div class="barswrap"><div class="bars" aria-hidden="true" /></div>

  <DropZone @links="onDropped" @empty="fail(`That didn't have a link in it.`)" />

  <main>
    <section class="deck">
      <AlertBar :message="message" @dismiss="clear" />

      <h1>Paste a video link</h1>
      <textarea
        v-model="urlsText"
        rows="2"
        aria-label="Video links"
        placeholder="https://example.com/watch/123&#10;One link per line"
        @keydown.enter.meta.prevent="save"
        @keydown.enter.ctrl.prevent="save"
      />

      <div class="controls">
        <QualityPicker
          :model-value="settings.fmt"
          :pinned="pinned"
          :pinned-label="pinnedLabel"
          @update:model-value="settings.fmt = $event; touchedQuality = true"
          @unpin="unpin"
        />
        <button class="quiet" :disabled="probing" @click="checkLink">
          {{ probing ? 'Reading…' : 'Check link' }}
        </button>
        <button :disabled="saving" @click="save">{{ saveLabel }}</button>
      </div>

      <div class="where">
        <span>Saving to <code>{{ whereTo }}</code></span>
        <button v-if="chooseFolder" class="linkish" @click="pickFolder">Change…</button>
        <span class="chips">
          <Disclosure
            :open="optionsOpen"
            shut="More options"
            opened="Fewer options"
            @toggle="optionsOpen = !optionsOpen"
          />
        </span>
      </div>

      <SettingsPanels
        v-model="settings"
        :open="optionsOpen"
        :default-dir="app.resolved_out_dir || '~/Downloads/vidgrab'"
        @open-settings="sheetOpen = true"
      />

      <div v-if="probing" class="hint">Reading the link…</div>
      <ProbeResult v-else-if="probe" :probe="probe" :pinned="pinned" @pick="onPick" />
    </section>

    <h2>
      Saving now
      <span v-if="live.length" class="state">{{ live.length }} in progress</span>
    </h2>
    <TransitionGroup name="card" tag="div" class="cards">
    <JobCard
      v-for="job in live"
      :key="job.id"
      :job="job"
      @cancel="act(() => api.cancel(job.id))"
      @retry="act(() => api.retry(job.id))"
      @open="act(() => api.open(job.id))"
      @reveal="act(() => api.reveal(job.id))"
    />
    </TransitionGroup>
    <div v-if="!live.length" class="empty">
      Nothing saving right now. Paste a link above to start.
    </div>

    <h2>
      Finished
      <button class="linkish" @click="act(() => api.clear())">Clear list</button>
    </h2>
    <TransitionGroup name="card" tag="div" class="cards">
    <JobCard
      v-for="job in finished"
      :key="job.id"
      :job="job"
      @cancel="act(() => api.cancel(job.id))"
      @retry="act(() => api.retry(job.id))"
      @open="act(() => api.open(job.id))"
      @reveal="act(() => api.reveal(job.id))"
    />
    </TransitionGroup>
    <div v-if="!finished.length" class="empty">Finished videos will be listed here.</div>
  </main>

  <footer>{{ engineLine }}</footer>
</template>
