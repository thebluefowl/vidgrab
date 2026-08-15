<script setup lang="ts">
import { computed } from 'vue'
import { ICONS, type IconDef, type IconName } from '../icons'

const props = withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 16 })

// Annotated: `satisfies` in icons.ts narrows each entry to its own literal type,
// so the ones without `fill` would not have the key at all without this.
const icon = computed<IconDef>(() => ICONS[props.name])
</script>

<template>
  <!-- Decorative by default: every icon here sits beside a text label, so
       announcing it again would just be noise for a screen reader. -->
  <svg
    class="icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    :fill="icon.fill ? 'currentColor' : 'none'"
    :stroke="icon.fill ? 'none' : 'currentColor'"
    stroke-width="1.8"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <path v-for="d in icon.d" :key="d" :d="d" />
  </svg>
</template>
