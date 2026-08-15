<script setup lang="ts">
import { clock, size } from '../format'
import type { Format, Probe } from '../types'

const props = defineProps<{ probe: Probe; pinned: string }>()
const emit = defineEmits<{ pick: [formatId: string, label: string] }>()

/** Highest quality first — the table reads top-down like the menu does. */
const rows = () =>
  props.probe.kind === 'video' ? props.probe.formats.slice().reverse() : []

function resolution(f: Format): string {
  if (f.height) return `${f.height}p`
  return f.acodec && f.acodec !== 'none' ? 'audio' : '—'
}
const codec = (c: string | null) => (c || '—').split('.')[0]

function pick(f: Format) {
  emit('pick', f.format_id, `${resolution(f)} ${f.ext ?? ''}`.trim())
}
</script>

<template>
  <template v-if="probe.kind === 'video'">
    <div class="found">
      <img v-if="probe.thumbnail" :src="probe.thumbnail" alt="" />
      <div>
        <div class="t">{{ probe.title }}</div>
        <div class="d">
          {{ probe.uploader || '' }}
          <template v-if="probe.duration"> · {{ clock(probe.duration) }}</template>
          <template v-if="probe.is_live"> · live right now</template>
        </div>
        <div class="d">
          {{ probe.formats.length }} versions available — pick a row to save that exact
          one, or leave the quality menu alone.
        </div>
      </div>
    </div>

    <div class="tablewrap">
      <table>
        <thead>
          <tr>
            <th>Quality</th><th>Type</th><th>FPS</th>
            <th>Size</th><th>Codecs</th><th>Note</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="f in rows()"
            :key="f.format_id"
            class="pick"
            :class="{ sel: pinned === f.format_id }"
            @click="pick(f)"
          >
            <td>{{ resolution(f) }}</td>
            <td>{{ f.ext }}</td>
            <td>{{ f.fps || '' }}</td>
            <td>{{ size(f.filesize) }}</td>
            <td>{{ codec(f.vcodec) }}/{{ codec(f.acodec) }}</td>
            <td>{{ f.note }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </template>

  <template v-else>
    <div class="found">
      <div>
        <div class="t">{{ probe.title }}</div>
        <div class="d">
          A playlist with {{ probe.count }} videos. Turn on “Whole playlist” under More
          options to save them all.
        </div>
      </div>
    </div>
    <div class="tablewrap">
      <table>
        <tbody>
          <tr v-for="(e, i) in probe.entries" :key="e.url || i">
            <td>{{ i + 1 }}</td>
            <td>{{ e.title }}</td>
            <td>{{ clock(e.duration) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </template>
</template>
