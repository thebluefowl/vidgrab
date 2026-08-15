<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'

const emit = defineEmits<{ links: [urls: string[]]; empty: [] }>()

// Dragging from a browser hands over text/uri-list; dragging selected text or a
// title hands over text/plain, which may still have a URL buried in it.
const URL_IN = /https?:\/\/[^\s<>"']+/g

const over = ref(false)
// dragenter/dragleave fire for every child element the pointer crosses, so a
// plain boolean would flicker. Counting entries against leaves does not.
let depth = 0

function onEnter(e: DragEvent) {
  e.preventDefault()
  if (++depth === 1) over.value = true
}
function onOver(e: DragEvent) {
  e.preventDefault()
}
function onLeave() {
  if (--depth <= 0) {
    depth = 0
    over.value = false
  }
}
function onDrop(e: DragEvent) {
  e.preventDefault()
  depth = 0
  over.value = false
  const text =
    e.dataTransfer?.getData('text/uri-list') || e.dataTransfer?.getData('text') || ''
  const found = text.match(URL_IN)
  if (!found) emit('empty')
  else emit('links', found)
}

onMounted(() => {
  addEventListener('dragenter', onEnter)
  addEventListener('dragover', onOver)
  addEventListener('dragleave', onLeave)
  addEventListener('drop', onDrop)
})
onUnmounted(() => {
  removeEventListener('dragenter', onEnter)
  removeEventListener('dragover', onOver)
  removeEventListener('dragleave', onLeave)
  removeEventListener('drop', onDrop)
})
</script>

<template>
  <div class="drop" :class="{ on: over }" aria-hidden="true">
    <div>
      Drop the link to save it
      <small>A link from any browser, or a page you dragged</small>
    </div>
  </div>
</template>
