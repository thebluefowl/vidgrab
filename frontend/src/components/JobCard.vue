<script setup lang="ts">
import { computed } from 'vue'
import Icon from './Icon.vue'
import { WORDS, clock, explain, isLive, size } from '../format'
import type { Job } from '../types'

const props = defineProps<{ job: Job }>()
defineEmits<{ cancel: []; retry: []; open: []; reveal: [] }>()

const SEGMENTS = 24

const live = computed(() => isLive(props.job.status))
const pct = computed(() => (props.job.status === 'done' ? 100 : props.job.percent))
// No percentage yet on a running job: the meter pulses rather than sitting at
// zero, which would read as stuck.
const unknown = computed(() => live.value && !pct.value)
const lit = computed(() => Math.round((pct.value / 100) * SEGMENTS))
const showMeter = computed(() => live.value || props.job.status === 'done')

const meta = computed(() => {
  const j = props.job
  switch (j.status) {
    case 'downloading':
      if (!j.downloaded) return 'Starting…'
      return (
        `${size(j.downloaded)}${j.total ? ` of ${size(j.total)}` : ''} · ${size(j.speed)}/s` +
        (j.eta ? ` · about ${clock(j.eta)} left` : '') +
        (j.external_failed ? ' · switched to the built-in transfer' : '')
      )
    case 'error':
      return explain(j.error)
    case 'done':
      return j.filename ? j.filename.split('/').slice(-1)[0] : j.out_dir
    case 'cancelled':
      return 'You stopped this. Try again picks up where it left off.'
    default:
      return ''
  }
})
const bad = computed(() => props.job.status === 'error' || props.job.status === 'cancelled')
</script>

<template>
  <article class="card" :class="job.status">
    <div class="head">
      <div class="name" :title="job.url">{{ job.title }}</div>
      <div v-if="pct" class="pct">{{ pct.toFixed(0) }}%</div>
      <div class="state">{{ WORDS[job.status] ?? job.status }}</div>

      <button v-if="live" class="quiet" @click="$emit('cancel')">
        <Icon name="stop" :size="14" />Stop
      </button>
      <template v-if="job.status === 'done'">
        <button class="quiet" @click="$emit('open')">
          <Icon name="play" :size="14" />Play
        </button>
        <button class="quiet" @click="$emit('reveal')">
          <Icon name="folder" :size="15" />Show file
        </button>
      </template>
      <button v-if="bad" class="quiet" @click="$emit('retry')">
        <Icon name="retry" :size="15" />Try again
      </button>
    </div>

    <div v-if="showMeter" class="vu" :class="{ unknown }">
      <s v-for="i in SEGMENTS" :key="i" :class="{ lit: i <= lit }" />
    </div>

    <div
      v-if="meta"
      class="meta"
      :class="{ bad }"
      :title="job.status === 'error' ? job.error : undefined"
    >
      {{ meta }}
    </div>
  </article>
</template>
