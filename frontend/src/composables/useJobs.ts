import { computed, onUnmounted, ref } from 'vue'
import { api } from '../api'
import { isLive } from '../format'
import type { Job } from '../types'

/** One reading of total download speed, taken on every poll. */
export interface SpeedSample {
  t: number
  bps: number
}

// 90 seconds of history at the poll rate is what the speed graph shows.
const HISTORY_MS = 90_000

/**
 * Polls the queue.
 *
 * The poll only swaps the array; Vue's keyed diff touches the few nodes whose
 * numbers actually moved. Each poll also records the combined speed of
 * everything saving, so the speed graph has a history without the server
 * keeping one.
 */
export function useJobs(intervalMs = 700) {
  const jobs = ref<Job[]>([])
  const connected = ref(true)
  const speed = ref<SpeedSample[]>([])
  let busy = false

  // Bytes each saving job had at the previous poll. yt-dlp's own speed figure
  // spikes to absurd values on fast fragments, so the graph uses bytes that
  // actually landed between polls instead.
  let last = { t: 0, bytes: new Map<string, number>() }
  let total = 0
  let win: { t: number; total: number }[] = []

  function record(list: Job[]) {
    const now = Date.now()
    const bytes = new Map<string, number>()
    let moved = 0
    for (const j of list) {
      if (j.status !== 'downloading') continue
      bytes.set(j.id, j.downloaded)
      const before = last.bytes.get(j.id)
      if (before !== undefined) moved += Math.max(0, j.downloaded - before)
    }
    // Segmented streams land bytes a piece at a time, so a single poll is lumpy:
    // rate over the last ~3 seconds of polls instead.
    const gap = last.t && now - last.t > 5000
    total = gap ? 0 : total + moved
    win = [...(gap ? [] : win.filter((w) => now - w.t <= 3000)), { t: now, total }]
    const span = (now - win[0].t) / 1000
    // First polls, or after a gap (tab asleep): no honest delta yet, so use the reported speeds.
    const bps =
      span >= 1
        ? (total - win[0].total) / span
        : list.filter((j) => j.status === 'downloading').reduce((sum, j) => sum + (j.speed || 0), 0)
    last = { t: now, bytes }
    const kept = speed.value.filter((s) => now - s.t <= HISTORY_MS)
    // Idle for the whole window: drop the history so the next burst starts clean.
    speed.value = bps || kept.some((s) => s.bps) ? [...kept, { t: now, bps }] : []
  }

  async function refresh() {
    if (busy) return
    busy = true
    try {
      jobs.value = await api.jobs()
      connected.value = true
      record(jobs.value)
    } catch {
      // Deliberately not raised to the error bar: it would fire on every poll.
      // The status pill says it once, and any action the user takes reports its
      // own failure.
      connected.value = false
    } finally {
      busy = false
    }
  }

  const timer = setInterval(refresh, intervalMs)
  onUnmounted(() => clearInterval(timer))
  refresh()

  const live = computed(() => jobs.value.filter((j) => isLive(j.status)))
  // Newest first: the thing you just finished is the thing you want.
  const finished = computed(() => jobs.value.filter((j) => !isLive(j.status)).reverse())

  return { jobs, live, finished, connected, speed, refresh, HISTORY_MS }
}
