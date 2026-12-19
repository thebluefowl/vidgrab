<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { shortenHome } from '../format'
import type { AppSettings, EngineStatus, Settings } from '../types'

const props = defineProps<{
  section?: string
  settings: AppSettings
  engine: EngineStatus | null
  /** Present only inside the app window. */
  chooseFolder: ((current: string) => Promise<string>) | null
  /** yt-dlp, python, ffmpeg and aria2c versions, one line. */
  engineLine: string
}>()

// Network options belong to the download form (App owns them) and last until the app quits.
const dl = defineModel<Settings>('download', { required: true })
const emit = defineEmits<{
  close: []
  save: [patch: Partial<AppSettings>]
  failed: [message: string]
}>()

// Sites change every week and the app ships a frozen yt-dlp, so this is the
// control that keeps it working rather than a nicety.
const checking = ref(false)
const engineNote = ref('')

async function checkEngine() {
  checking.value = true
  engineNote.value = ''
  try {
    const r = await api.updateEngine()
    engineNote.value = r.message
  } catch (e) {
    emit('failed', (e as Error).message)
  } finally {
    checking.value = false
  }
}

// Pairing secret for the Chrome extension; fetched on demand, never shown.
const extDir = ref('')
const copied = ref(false)
async function copyToken() {
  try {
    const r = await fetch('/api/extension-token').then((x) => x.json())
    extDir.value = r.extension_dir || ''
    await navigator.clipboard.writeText(r.token)
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    emit('failed', 'Could not copy the token.')
  }
}
const pairing = ref(false)
const paired = ref(false)
const extSeen = () => fetch('/api/extension-token').then((x) => x.json()).then((r) => r.seen as number).catch(() => 0)
async function connect() {
  try {
    const before = await extSeen()
    await api.pairStart(dl.value.cookies_from_browser)
    pairing.value = true
    paired.value = false
    // Watch for the extension claiming the code, for as long as the code is valid.
    for (const end = Date.now() + 120000; pairing.value && Date.now() < end; ) {
      await new Promise((r) => setTimeout(r, 1000))
      if ((await extSeen()) > before) paired.value = true
      if (paired.value) break
    }
    pairing.value = false
  } catch (e) {
    pairing.value = false
    emit('failed', (e as Error).message)
  }
}
onMounted(() =>
  fetch('/api/extension-token').then((x) => x.json()).then((r) => (extDir.value = r.extension_dir || '')).catch(() => {}),
)

const SOURCE_NOTE: Record<string, string> = {
  bundled: 'shipped with the app',
  updated: 'updated',
  environment: 'from this environment',
  missing: 'not found',
}

// Edited locally so a half-typed value is never pushed to the server; each
// control commits on change.
const draft = ref<AppSettings>({ ...props.settings })
watch(() => props.settings, (s) => (draft.value = { ...s }), { deep: true })

function commit<K extends keyof AppSettings>(key: K, value: AppSettings[K]) {
  draft.value[key] = value
  emit('save', { [key]: value } as Partial<AppSettings>)
}

async function pickFolder() {
  if (!props.chooseFolder) return
  const picked = await props.chooseFolder(draft.value.out_dir)
  if (picked) commit('out_dir', picked)
}

const SECTIONS = [
  ['appearance', 'Appearance & app'],
  ['downloads', 'Downloads'],
  ['network', 'Network & sign-in'],
  ['extension', 'Browser extension'],
  ['engine', 'Engine'],
] as const
const scroller = ref<HTMLElement | null>(null)
const active = ref<string>(props.section || 'appearance')
function go(id: string) {
  active.value = id
  scroller.value?.querySelector(`#s-${id}`)?.scrollIntoView({ block: 'start' })
}
onMounted(() => nextTick(() => props.section && go(props.section)))
</script>

<template>
  <div class="spage">
    <nav class="snav" aria-label="Settings sections">
      <button v-for="[id, name] in SECTIONS" :key="id" type="button" :class="{ on: active === id }" @click="go(id)">{{ name }}</button>
    </nav>
    <div ref="scroller" class="sbody">
      <div class="scol">
      <section id="s-appearance">
        <h3>Appearance &amp; app</h3>
      <div class="setting">
        <div class="lbl">
          <b>Appearance</b>
          <em>Auto follows your system.</em>
        </div>
        <div class="seg">
          <button
            v-for="t in (['auto', 'light', 'dark'] as const)"
            :key="t"
            type="button"
            class="quiet"
            :class="{ on: draft.theme === t }"
            @click="commit('theme', t)"
          >
            {{ t }}
          </button>
        </div>
      </div>

      <div class="switches sheetswitches">
        <label :title="settings.clipboard ? undefined : 'No clipboard tool available on this system'">
          <input
            type="checkbox"
            :checked="draft.watch_clipboard"
            :disabled="!settings.clipboard"
            @change="commit('watch_clipboard', ($event.target as HTMLInputElement).checked)"
          />
          <span>Watch my clipboard<em>Copy any video link and it saves itself</em></span>
        </label>
        <label>
          <input
            type="checkbox"
            :checked="draft.notify"
            @change="commit('notify', ($event.target as HTMLInputElement).checked)"
          />
          <span>Notify me when a download finishes<em>Desktop notification</em></span>
        </label>
        <label>
          <input
            type="checkbox"
            :checked="draft.resume_on_launch"
            @change="commit('resume_on_launch', ($event.target as HTMLInputElement).checked)"
          />
          <span>Pick up unfinished downloads on launch<em>Continues from the partial file</em></span>
        </label>
      </div>

      </section>

      <section id="s-downloads">
        <h3>Downloads</h3>
      <div class="setting">
        <div class="lbl">
          <b>Start new downloads at</b>
          <em>What the quality dial says when the app opens.</em>
        </div>
        <select
          style="flex: 0 0 190px"
          :value="draft.quality"
          @change="commit('quality', ($event.target as HTMLSelectElement).value)"
        >
          <option value="best">Best available</option>
          <option value="1080p">Full HD (1080p)</option>
          <option value="720p">HD (720p)</option>
          <option value="480p">Standard (480p)</option>
          <option value="smallest">Smallest file</option>
          <option value="audio">Audio only</option>
        </select>
      </div>

      <div class="setting">
        <div class="lbl">
          <b>Download at once</b>
          <em>More is not always faster; the link is usually the limit.</em>
        </div>
        <select
          style="flex: 0 0 90px"
          :value="String(draft.workers)"
          @change="commit('workers', Number(($event.target as HTMLSelectElement).value))"
        >
          <option v-for="n in 8" :key="n" :value="String(n)">{{ n }}</option>
        </select>
      </div>

      <div class="setting">
        <div class="lbl">
          <b>Save videos to</b>
          <em><code>{{ shortenHome(settings.resolved_out_dir) }}</code></em>
        </div>
        <div class="seg">
          <button v-if="chooseFolder" class="quiet" @click="pickFolder">Choose…</button>
          <button
            v-if="draft.out_dir"
            class="quiet"
            @click="commit('out_dir', '')"
          >
            Reset
          </button>
        </div>
      </div>
      <input
        v-if="!chooseFolder"
        v-model="draft.out_dir"
        type="text"
        placeholder="~/Downloads/vidgrab"
        @change="commit('out_dir', draft.out_dir)"
      />

        <input
          v-if="!chooseFolder"
          v-model="draft.out_dir"
          type="text"
          placeholder="~/Downloads/vidgrab"
          @change="commit('out_dir', draft.out_dir)"
        />
      </section>

      <section id="s-network">
        <h3>Network &amp; sign-in</h3>
        <p class="hint">For new downloads, until you quit vidgrab.</p>
        <div class="grid3">
        <label>
          <span>Sign in as me, using cookies from</span>
          <select v-model="dl.cookies_from_browser">
            <option value="">Don't use my cookies</option>
            <option>chrome</option><option>safari</option><option>firefox</option>
            <option>edge</option><option>brave</option><option>chromium</option>
            <option>vivaldi</option><option>opera</option>
          </select>
        </label>
        <label>
          <span>Proxy</span>
          <input v-model="dl.proxy" type="text" placeholder="socks5://127.0.0.1:1080" />
        </label>
        <label>
          <span>Speed limit</span>
          <input v-model="dl.rate_limit" type="text" placeholder="unlimited, or 2M" />
        </label>
        <label>
          <span>Parallel pieces</span>
          <input v-model="dl.connections" type="text" inputmode="numeric" placeholder="16" />
        </label>
        <label>
          <span>Transfer method</span>
          <select v-model="dl.downloader">
            <option value="auto">Automatic (fastest)</option>
            <option value="native">Built-in (exact progress)</option>
            <option value="aria2c">aria2c (estimated progress)</option>
          </select>
        </label>
        </div>
        <p class="hint">
          Cookies let vidgrab reach videos your own account can see. Encrypted (DRM) videos
          are refused either way.
        </p>
      </section>

      <section id="s-extension">
        <h3>Browser extension</h3>
      <div class="setting">
        <div class="lbl">
          <b>Browser extension</b>
          <em>
            Send videos from your browser with your real session, for sites that block downloads.
            <template v-if="pairing">
              Waiting for the extension… (load it first: brave://extensions → Developer mode → Load unpacked
              → <code>{{ shortenHome(extDir) || 'the extension folder' }}</code>)
            </template>
            <template v-else-if="paired"><b>Connected ✓</b></template>
            <template v-else>Load it once as an unpacked extension, then connect.</template>
          </em>
        </div>
        <div class="seg">
          <button class="pill" @click="connect">Connect extension</button>
          <button class="quiet" @click="copyToken">{{ copied ? 'Copied' : 'Copy token' }}</button>
        </div>
      </div>

      </section>

      <section id="s-engine">
        <h3>Engine</h3>
      <div class="setting">
        <div class="lbl">
          <b>Download engine</b>
          <em v-if="engineNote">{{ engineNote }}</em>
          <em v-else-if="engine">
            yt-dlp {{ engine.version }} — {{ SOURCE_NOTE[engine.source] ?? engine.source }}.
            Sites change constantly; updating fixes most failures.
          </em>
        </div>
        <div class="seg">
          <button class="quiet" :disabled="checking" @click="checkEngine">
            {{ checking ? 'Checking…' : 'Check for updates' }}
          </button>
        </div>
      </div>

        <p class="engine-line">{{ engineLine }}</p>
      </section>
      </div>
    </div>
  </div>
</template>
