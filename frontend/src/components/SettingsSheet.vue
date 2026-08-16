<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'
import { shortenHome } from '../format'
import type { AppSettings, EngineStatus } from '../types'

const props = defineProps<{
  open: boolean
  settings: AppSettings
  engine: EngineStatus | null
  /** Present only inside the app window. */
  chooseFolder: ((current: string) => Promise<string>) | null
}>()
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

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.open) emit('close')
}
onMounted(() => document.addEventListener('keydown', onKey))
onUnmounted(() => document.removeEventListener('keydown', onKey))
</script>

<template>
  <div v-if="open" class="sheetwrap" @click.self="$emit('close')">
    <section class="sheet" role="dialog" aria-modal="true" aria-label="Settings">
      <header class="sheethead">
        <h2>Settings</h2>
        <button class="linkish" @click="$emit('close')">Done</button>
      </header>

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

      <p class="hint">Settings apply immediately and are remembered between launches.</p>
    </section>
  </div>
</template>
