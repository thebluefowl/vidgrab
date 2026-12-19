<script setup lang="ts">
import { computed } from 'vue'
import Thumb from './Thumb.vue'
import { cleanTitle, failure, isLive, qualityLabel, site, size, when } from '../format'
import type { Job } from '../types'

const props = defineProps<{ job: Job; index: number; selected: boolean }>()
defineEmits<{ select: [] }>()

const live = computed(() => isLive(props.job.status))
const bad = computed(() => props.job.status === 'error' || props.job.status === 'cancelled')
const fail = computed(() => (props.job.status === 'error' ? failure(props.job.error) : null))
const pct = computed(() =>
  props.job.status === 'processing' ? 100 : Math.min(100, Math.max(0, props.job.percent || 0)),
)
const sub = computed(() => {
  const j = props.job
  const s = site(j.url)
  if (bad.value) return [s, j.tries > 1 ? `${j.tries} tries` : ''].filter(Boolean).join(' · ')
  if (j.status === 'done') return [s, when(j.finished)].filter(Boolean).join(' · ')
  return s
})
const right = computed(() => {
  const j = props.job
  switch (j.status) {
    case 'downloading': return j.percent ? `${Math.round(j.percent)}%` : 'Starting'
    case 'processing': return 'Finishing'
    case 'queued': return 'Waiting'
    case 'probing': return 'Reading'
    case 'done': return size(j.total || j.downloaded) === '—' ? 'Saved' : size(j.total || j.downloaded)
    case 'cancelled': return 'Stopped'
    default: return fail.value?.tag ?? 'Failed'
  }
})
</script>

<template>
  <div
    class="row"
    :class="{ sel: selected }"
    role="option"
    :aria-selected="selected"
    :data-id="job.id"
    @click="$emit('select')"
  >
    <span class="n">{{ String(index).padStart(2, '0') }}</span>
    <Thumb :url="job.url" :src="job.thumbnail" />
    <span class="t" :title="job.url">{{ cleanTitle(job.title) }}<small>{{ sub }}</small></span>
    <span class="c">{{ bad ? '—' : qualityLabel(job.format) }}</span>
    <span class="r">
      <i
        v-if="bad"
        class="dot"
        :class="{ warn: fail?.warn, idle: job.status === 'cancelled' }"
        aria-hidden="true"
      />{{ right }}
    </span>
    <span v-if="live" class="prog" aria-hidden="true"><i :style="{ width: pct + '%' }" /></span>
  </div>
</template>
