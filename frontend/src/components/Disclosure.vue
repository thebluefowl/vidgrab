<script setup lang="ts">
import Icon from './Icon.vue'

defineProps<{
  open: boolean
  /** Label when shut, and when open — "More options" / "Fewer options". */
  shut: string
  opened: string
}>()
defineEmits<{ toggle: [] }>()
</script>

<template>
  <button class="chip" type="button" :aria-expanded="open" @click="$emit('toggle')">
    <Icon :name="open ? 'minus' : 'plus'" :size="14" />{{ open ? opened : shut }}
  </button>
</template>
