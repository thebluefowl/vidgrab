import { computed, onUnmounted, ref } from 'vue'
import { api } from '../api'
import { isLive } from '../format'
import type { Job } from '../types'

/**
 * Polls the queue.
 *
 * The old UI rebuilt every card's HTML on each poll and re-attached every
 * handler. Here the poll only swaps the array; Vue's keyed diff touches the few
 * nodes whose numbers actually moved.
 */
export function useJobs(intervalMs = 700) {
  const jobs = ref<Job[]>([])
  const connected = ref(true)
  let busy = false

  async function refresh() {
    if (busy) return
    busy = true
    try {
      jobs.value = await api.jobs()
      connected.value = true
    } catch {
      // Deliberately not raised to the error bar: it would fire on every poll.
      // The lamp says it once, and any action the user takes reports its own
      // failure.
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

  return { jobs, live, finished, connected, refresh }
}
