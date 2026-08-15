<script setup lang="ts">
import Icon from './Icon.vue'

defineProps<{ message: string }>()
defineEmits<{ dismiss: [] }>()
</script>

<template>
  <div v-if="message" class="alert" role="alert">
    <p>{{ message }}</p>
    <button type="button" aria-label="Dismiss" @click="$emit('dismiss')">
      <Icon name="close" :size="16" />
    </button>
  </div>
</template>
