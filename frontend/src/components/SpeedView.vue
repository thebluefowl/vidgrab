<script setup lang="ts">
import { computed } from 'vue'
import { clock, size } from '../format'
import type { SpeedSample } from '../composables/useJobs'
import type { Job } from '../types'

const props = defineProps<{
  samples: SpeedSample[]
  windowMs: number
  live: Job[]
  canOpen: boolean
  /** The selected download, when it is one of the live ones. */
  current?: Job | null
}>()
defineEmits<{ stopAll: []; stopOne: []; openFolder: [] }>()

const BARS = 72
const now = computed(() => props.samples.at(-1)?.t ?? Date.now())
const current = computed(() => props.samples.at(-1)?.bps ?? 0)
const peak = computed(() => Math.max(0, ...props.samples.map((s) => s.bps)))

// The big numeral: always MB/s with one decimal, so the unit never jumps
// between KB, MB and GB and the digits don't reflow on every poll.
const big = computed(() => {
  const [whole, dec] = (current.value / 1e6).toFixed(1).split('.')
  return { whole, dec: `.${dec}`, unit: 'MB/s' }
})

// Buckets sit on fixed time boundaries, so a bar keeps its height until it
// scrolls off; binning relative to the latest sample made every bar shimmer.
const bars = computed(() => {
  const slice = props.windowMs / BARS
  const last = Math.floor(now.value / slice)
  const out = new Array<number>(BARS).fill(0)
  for (const s of props.samples) {
    const i = BARS - 1 - (last - Math.floor(s.t / slice))
    if (i >= 0 && i < BARS) out[i] = Math.max(out[i], s.bps)
  }
  // The scale steps through round numbers (1, 2, 5 × 10^n) and only moves when
  // the peak crosses one, instead of rescaling every bar on every poll.
  const top = nice(Math.max(...out, 1))
  return out.map((v) => (v ? Math.max(3, (v / top) * 100) : 0))
})
function nice(v: number): number {
  const p = 10 ** Math.floor(Math.log10(v))
  return ([1, 2, 5, 10].find((m) => m * p >= v) ?? 10) * p
}

const left = computed(() =>
  props.live.reduce((n, j) => n + (j.status === 'downloading' && j.total ? Math.max(0, j.total - j.downloaded) : 0), 0),
)
const eta = computed(() => Math.max(0, ...props.live.map((j) => (j.status === 'downloading' ? j.eta || 0 : 0))))
const secs = Math.round(props.windowMs / 1000)
const ticks = [secs, Math.round(secs * 0.66), Math.round(secs * 0.33)]
</script>

<template>
  <div class="eyebrow">{{ live.length ? 'Saving now' : 'Idle' }}</div>
  <div class="bignum" :aria-label="`${big.whole}${big.dec} ${big.unit}`">
    <span>{{ big.whole }}</span><span class="dim">{{ big.dec }}</span><small>{{ big.unit }}</small>
  </div>
  <div class="meta">
    <div><em>Saving</em><b>{{ live.length }}</b></div>
    <div><em>Left</em><b>{{ left ? size(left) : '—' }}</b></div>
    <div><em>Time left</em><b>{{ eta ? clock(eta) : '—' }}</b></div>
    <div><em>Peak</em><b>{{ peak ? `${size(peak)}/s` : '—' }}</b></div>
  </div>

  <div class="bars" aria-hidden="true">
    <div class="barrow">
      <i v-for="(h, i) in bars" :key="i" :class="{ now: i === BARS - 1 }" :style="{ height: h + '%' }" />
    </div>
    <div class="ticks">
      <span v-for="t in ticks" :key="t">{{ t }}s</span>
      <span class="nowlabel">now</span>
    </div>
  </div>

  <div class="acts">
    <button v-if="current" class="pill" @click="$emit('stopOne')">Stop this one<kbd>⌫</kbd></button>
    <button v-if="live.length > (current ? 1 : 0)" class="txt" @click="$emit('stopAll')">Stop all</button>
    <button v-if="canOpen" class="txt" @click="$emit('openFolder')">Open folder</button>
  </div>
</template>
