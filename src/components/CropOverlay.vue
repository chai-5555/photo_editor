<script setup lang="ts">
import { computed } from 'vue'
import { useEditorStore } from '@/stores/editor'
import { dragRect, fullRect, minimumSize, normalizedRatio, type Handle } from '@/utils/crop'
import type { CropRect } from '@/types'

const store = useEditorStore()
const handles = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'] as const
const selection = computed(() => {
  const [x, y, w, h] = store.cropDraft?.rect ?? fullRect
  return { left: x * 100 + '%', top: y * 100 + '%', width: w * 100 + '%', height: h * 100 + '%' }
})

let drag: {
  pointer: number
  start: CropRect
  x: number
  y: number
  frame: DOMRect
  handle: Handle
} | null = null

function begin(event: PointerEvent) {
  if (drag || !store.cropDraft || event.button !== 0) return
  const layer = event.currentTarget as HTMLElement
  const handle = (event.target as HTMLElement).dataset.handle as Handle | undefined
  if (!handle) return
  layer.setPointerCapture(event.pointerId)
  drag = {
    pointer: event.pointerId, handle, x: event.clientX, y: event.clientY,
    start: store.cropDraft.rect ?? fullRect, frame: layer.getBoundingClientRect(),
  }
}

function move(event: PointerEvent) {
  const draft = store.cropDraft
  if (!drag || !draft || event.pointerId !== drag.pointer) return
  const { x, y, frame, start, handle } = drag
  const dx = (event.clientX - x) / frame.width
  const dy = (event.clientY - y) / frame.height
  draft.rect = dragRect(start, handle, dx, dy, normalizedRatio(draft.ratio, store.cropSize, store.originalSize),
    minimumSize(store.cropSize, frame, store.originalSize), frame)
}

function end(event: PointerEvent) {
  if (event.pointerId === drag?.pointer) drag = null
}
</script>

<template>
  <div
    class="crop-overlay"
    @pointerdown.prevent="begin"
    @pointermove="move"
    @pointerup="end"
    @pointercancel="end"
    @lostpointercapture="end"
  >
    <div class="selection" :style="selection" data-handle="move">
      <span v-for="handle in handles" :key="handle" class="grip" :class="handle" :data-handle="handle" />
    </div>
  </div>
</template>

<style scoped>
.crop-overlay {
  position: absolute;
  inset: 0;
  touch-action: none;
  user-select: none;
}
.selection {
  position: absolute;
  cursor: move;
  box-shadow: 0 0 0 100vmax rgb(3 6 13 / 62%), inset 0 0 0 1px rgb(255 255 255 / 92%);
}
.selection::before,
.selection::after {
  content: '';
  position: absolute;
  inset: 0 33.333%;
  border-inline: 1px solid rgb(255 255 255 / 55%);
  filter: drop-shadow(0 1px 1px rgb(0 0 0 / 38%));
  pointer-events: none;
}
.selection::after {
  inset: 33.333% 0;
  border: 0;
  border-block: 1px solid rgb(255 255 255 / 55%);
}
.grip {
  position: absolute;
  width: min(24px, 31%);
  height: min(24px, 31%);
  transform: translate(-50%, -50%);
  display: grid;
  place-items: center;
  z-index: 1;
}
.grip::before {
  content: '';
  width: 9px;
  height: 9px;
  background: white;
  border-radius: 2px;
  box-shadow: 0 0 0 1px rgb(0 0 0 / 40%), 0 1px 4px rgb(0 0 0 / 45%);
}
.grip:hover::before { background: var(--accent-2); }
.nw, .w, .sw { left: 4px; }
.ne, .e, .se { left: calc(100% - 4px); }
.nw, .n, .ne { top: 4px; }
.sw, .s, .se { top: calc(100% - 4px); }
.n, .s { left: 50%; cursor: ns-resize; }
.e, .w { top: 50%; cursor: ew-resize; }
.nw, .se { cursor: nwse-resize; }
.ne, .sw { cursor: nesw-resize; }
.n::before, .s::before { width: min(18px, 100%); height: 4px; }
.e::before, .w::before { height: min(18px, 100%); width: 4px; }
</style>
