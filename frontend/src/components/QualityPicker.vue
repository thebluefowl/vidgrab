<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'

// The dial angle encodes the choice: swept left for small files, right for big
// ones, so the control reads at a glance without opening it.
const QUALITY = [
  {
    group: 'Video',
    items: [
      { v: 'best', n: 'Best available', d: 'Highest quality this page offers', tick: 40 },
      { v: '1080p', n: 'Full HD', d: '1080p', tick: 15 },
      { v: '720p', n: 'HD', d: '720p — noticeably smaller file', tick: -15 },
      { v: '480p', n: 'Standard', d: '480p', tick: -40 },
      { v: 'smallest', n: 'Smallest file', d: 'Lowest quality, quickest save', tick: -65 },
    ],
  },
  { group: 'Audio', items: [{ v: 'audio', n: 'Audio only', d: 'Save an MP3, no video', tick: 65 }] },
]
const ALL = QUALITY.flatMap((g) => g.items)

const props = defineProps<{
  /** The preset in the menu. */
  modelValue: string
  /** A format_id pinned from the link-check table, which overrides the menu. */
  pinned: string
  pinnedLabel: string
}>()
const emit = defineEmits<{ 'update:modelValue': [v: string]; unpin: [] }>()

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const menu = ref<HTMLElement | null>(null)

const current = computed(() => ALL.find((i) => i.v === props.modelValue) ?? ALL[0])

// Pinning an exact row overrides the quality menu, so the control says so rather
// than silently disagreeing with what will actually be saved.
const title = computed(() =>
  props.pinned
    ? props.pinnedLabel
      ? `Exact: ${props.pinnedLabel}`
      : `Exact version #${props.pinned}`
    : current.value.n,
)
const subtitle = computed(() =>
  props.pinned ? 'Click the row again to undo' : current.value.d,
)

function choose(v: string) {
  if (props.pinned) emit('unpin')
  emit('update:modelValue', v)
  open.value = false
  trigger.value?.focus()
}

function toggle() {
  open.value = !open.value
  if (open.value) {
    requestAnimationFrame(() => {
      const el =
        menu.value?.querySelector<HTMLButtonElement>('[aria-checked="true"]') ??
        menu.value?.querySelector<HTMLButtonElement>('button')
      el?.focus()
    })
  }
}

function onKeydown(e: KeyboardEvent) {
  const items = [...(menu.value?.querySelectorAll<HTMLButtonElement>('button') ?? [])]
  const here = items.indexOf(document.activeElement as HTMLButtonElement)
  if (e.key === 'Escape') {
    open.value = false
    trigger.value?.focus()
  } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    if (!open.value) return toggle()
    const next = e.key === 'ArrowDown' ? here + 1 : here - 1
    items[(next + items.length) % items.length]?.focus()
  } else if (e.key === 'Home' || e.key === 'End') {
    if (!open.value) return
    e.preventDefault()
    ;(e.key === 'Home' ? items[0] : items[items.length - 1])?.focus()
  }
}

function onDocClick(e: MouseEvent) {
  if (!root.value?.contains(e.target as Node)) open.value = false
}
onMounted(() => document.addEventListener('click', onDocClick))
onUnmounted(() => document.removeEventListener('click', onDocClick))
</script>

<template>
  <div ref="root" class="picker" :class="{ pinned }" @keydown="onKeydown">
    <button
      ref="trigger"
      type="button"
      aria-haspopup="true"
      :aria-expanded="open"
      @click="toggle"
    >
      <span class="dial" aria-hidden="true" :style="{ '--tick': `${current.tick}deg` }" />
      <span class="txt">
        <b>{{ title }}</b>
        <s>{{ subtitle }}</s>
      </span>
      <Icon class="caret" name="chevron-down" :size="15" />
    </button>

    <div ref="menu" class="menu" :class="{ open }" role="menu" aria-label="Quality">
      <template v-for="g in QUALITY" :key="g.group">
        <div class="grouplabel">{{ g.group }}</div>
        <button
          v-for="i in g.items"
          :key="i.v"
          type="button"
          role="menuitemradio"
          :aria-checked="!pinned && modelValue === i.v"
          @click="choose(i.v)"
        >
          <span class="n">{{ i.n }}</span>
          <span class="d">{{ i.d }}</span>
          <Icon
            v-if="!pinned && modelValue === i.v"
            class="tick"
            name="check"
            :size="15"
          />
        </button>
      </template>
    </div>
  </div>
</template>
