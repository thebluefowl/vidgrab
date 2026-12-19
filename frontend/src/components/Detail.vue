<script setup lang="ts">
import { computed } from 'vue'
import Thumb from './Thumb.vue'
import { cleanTitle, failure, qualityLabel, site, size, when } from '../format'
import type { Job } from '../types'

const props = defineProps<{ job: Job; browser?: string; opened?: boolean }>()
defineEmits<{ retry: []; fix: []; settings: []; remove: []; open: []; reveal: [] }>()

const bad = computed(() => props.job.status === 'error' || props.job.status === 'cancelled')
const f = computed(() =>
  props.job.status === 'error'
    ? failure(props.job.error)
    : { text: 'Try again picks up where it stopped.', head: 'Stopped', tag: 'Stopped', fix: 'none' as const, retry: true, warn: false },
)
const fixLabel = computed(() => (f.value.fix === 'cookies' ? `Open in ${props.browser || 'Chrome'}` : 'Add a proxy…'))
</script>

<template>
  <template v-if="bad">
    <div class="eyebrow">
      <i class="dot" :class="{ warn: f.warn, idle: job.status === 'cancelled' }" />{{
        job.status === 'cancelled' ? 'Stopped' : 'Couldn’t save'
      }}
    </div>
    <h1 class="head">{{ f.head }}<span class="dim">.</span></h1>
    <p class="lede">
      <template v-if="opened">
        Watching {{ browser || 'Chrome' }} for the video… pass any check there; vidgrab will pick it up.
        No extension? Sign in on the page, then press Try again to use {{ browser || 'Chrome' }}’s cookies.
      </template>
      <template v-else>{{ f.text }}</template>
    </p>
    <p v-if="f.fix === 'cookies' && !opened" class="hint" style="margin-top:8px">
      Opens the page in your browser so you can pass the check yourself.
      <button class="linkish" @click="$emit('settings')">Choose a different browser…</button>
    </p>
    <div class="meta">
      <div><em>Site</em><b>{{ site(job.url) || '—' }}</b></div>
      <div><em>Tries</em><b>{{ job.tries }}</b></div>
      <div><em>Last try</em><b>{{ when(job.finished || job.started, true) }}</b></div>
    </div>
    <pre v-if="job.error" class="raw">{{ job.error }}</pre>
    <div class="acts">
      <button v-if="f.fix !== 'none'" class="pill" @click="$emit('fix')">
        {{ fixLabel }}<kbd>⌘K</kbd>
      </button>
      <button v-if="f.retry" class="txt" @click="$emit('retry')">Try again<kbd>⌘R</kbd></button>
      <span class="sp" />
      <button class="txt" @click="$emit('remove')">Delete<kbd>⌫</kbd></button>
    </div>
  </template>

  <template v-else>
    <div class="eyebrow"><i class="dot ok" />Saved</div>
    <Thumb class="hero" :url="job.url" :src="job.thumbnail" />
    <h1 class="head small">{{ cleanTitle(job.title) }}</h1>
    <div class="meta">
      <div><em>Size</em><b>{{ size(job.total || job.downloaded) }}</b></div>
      <div><em>Quality</em><b>{{ qualityLabel(job.format) }}</b></div>
      <div><em>Site</em><b>{{ site(job.url) || '—' }}</b></div>
      <div><em>Saved</em><b>{{ when(job.finished, true) }}</b></div>
    </div>
    <div class="acts">
      <button class="pill" @click="$emit('open')">Play</button>
      <button class="txt" @click="$emit('reveal')">Show in Finder</button>
      <span class="sp" />
      <button class="txt" @click="$emit('remove')">Delete<kbd>⌫</kbd></button>
    </div>
  </template>
</template>
