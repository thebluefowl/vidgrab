<script setup lang="ts">
import { ref, watch } from 'vue'
import { swatch } from '../format'

const props = defineProps<{ url: string; src: string }>()
// A thumbnail that fails to load falls back to the same tonal swatch as none at all.
const broken = ref(false)
watch(() => props.src, () => (broken.value = false))
</script>

<template>
  <img
    v-if="src && !broken"
    class="thumb"
    :src="src"
    alt=""
    loading="lazy"
    referrerpolicy="no-referrer"
    @error="broken = true"
  />
  <span v-else class="thumb" :style="{ background: swatch(url) }" aria-hidden="true" />
</template>
