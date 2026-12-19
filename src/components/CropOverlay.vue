<script setup lang="ts">
import { computed, ref } from 'vue'
import { useEditorStore } from '@/stores/editor'
import type { CropRect } from '@/types'

type Handle = 'nw' | 'n' | 'ne' | 'e' | 'se' | 's' | 'sw' | 'w'

const store = useEditorStore()
const rootEl = ref<HTMLElement | null>(null)
const handles: Handle[] = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w']
const drag = ref<{
  mode: 'new' | 'move' | Handle
  startX: number
  startY: number
  initial: CropRect | null
  pointerId: number
} | null>(null)

const draft = computed(() => store.cropDraft)

const selectionStyle = computed(() => {
  const d = draft.value
  if (!d) return {}
  return {
    left: `${d.x * 100}%`,
    top: `${d.y * 100}%`,
    width: `${d.w * 100}%`,
    height: `${d.h * 100}%`,
  }
})

const clamp01 = (value: number) => Math.min(1, Math.max(0, value))

function bounds(): DOMRect | null {
  const el = rootEl.value
  if (!el) return null
  const rect = el.getBoundingClientRect()
  return rect.width > 0 && rect.height > 0 ? rect : null
}

function minSize(): { w: number; h: number } {
  const rect = bounds()
  if (!rect) return { w: 0.02, h: 0.02 }
  return {
    w: Math.max(0.02, 16 / rect.width),
    h: Math.max(0.02, 16 / rect.height),
  }
}

function pointOf(event: PointerEvent): { x: number; y: number } | null {
  const rect = bounds()
  if (!rect) return null
  return {
    x: clamp01((event.clientX - rect.left) / rect.width),
    y: clamp01((event.clientY - rect.top) / rect.height),
  }
}

function beginDrag(event: PointerEvent, mode: 'new' | 'move' | Handle, initial: CropRect | null) {
  const p = pointOf(event)
  if (!p) return
  event.preventDefault()
  drag.value = { mode, startX: p.x, startY: p.y, initial, pointerId: event.pointerId }
  rootEl.value?.setPointerCapture(event.pointerId)
}

function onRootDown(event: PointerEvent) {
  if (event.button !== 0) return
  const p = pointOf(event)
  if (!p) return
  beginDrag(event, 'new', null)
  store.setCropDraft({ x: p.x, y: p.y, w: 0, h: 0 })
}

function onMoveDown(event: PointerEvent) {
  if (event.button !== 0 || !draft.value) return
  beginDrag(event, 'move', { ...draft.value })
}

function onHandleDown(event: PointerEvent, handle: Handle) {
  if (event.button !== 0 || !draft.value) return
  beginDrag(event, handle, { ...draft.value })
}

function onPointerMove(event: PointerEvent) {
  const d = drag.value
  if (!d || event.pointerId !== d.pointerId) return
  const p = pointOf(event)
  if (!p) return
  const m = minSize()

  if (d.mode === 'new') {
    const x = Math.min(d.startX, p.x)
    const y = Math.min(d.startY, p.y)
    store.setCropDraft({
      x,
      y,
      w: Math.abs(p.x - d.startX),
      h: Math.abs(p.y - d.startY),
    })
    return
  }

  const init = d.initial
  if (!init) return
  const dx = p.x - d.startX
  const dy = p.y - d.startY

  if (d.mode === 'move') {
    store.setCropDraft({
      x: Math.min(Math.max(init.x + dx, 0), 1 - init.w),
      y: Math.min(Math.max(init.y + dy, 0), 1 - init.h),
      w: init.w,
      h: init.h,
    })
    return
  }

  let x0 = init.x
  let y0 = init.y
  let x1 = init.x + init.w
  let y1 = init.y + init.h
  if (d.mode.includes('w')) x0 = clamp01(init.x + dx)
  if (d.mode.includes('e')) x1 = clamp01(init.x + init.w + dx)
  if (d.mode.includes('n')) y0 = clamp01(init.y + dy)
  if (d.mode.includes('s')) y1 = clamp01(init.y + init.h + dy)
  if (d.mode.includes('w')) x0 = Math.min(x0, x1 - m.w)
  if (d.mode.includes('e')) x1 = Math.max(x1, x0 + m.w)
  if (d.mode.includes('n')) y0 = Math.min(y0, y1 - m.h)
  if (d.mode.includes('s')) y1 = Math.max(y1, y0 + m.h)
  x0 = clamp01(x0)
  y0 = clamp01(y0)
  x1 = clamp01(x1)
  y1 = clamp01(y1)
  store.setCropDraft({
    x: Math.min(x0, x1),
    y: Math.min(y0, y1),
    w: Math.abs(x1 - x0),
    h: Math.abs(y1 - y0),
  })
}

function finishDrag(event: PointerEvent) {
  const d = drag.value
  if (!d || event.pointerId !== d.pointerId) return
  drag.value = null
  if (rootEl.value?.hasPointerCapture(event.pointerId)) {
    rootEl.value.releasePointerCapture(event.pointerId)
  }
  if (d.mode !== 'new' || !draft.value) return
  const m = minSize()
  if (draft.value.w < m.w || draft.value.h < m.h) {
    store.clearCropDraft()
  }
}
</script>

<template>
  <div
    ref="rootEl"
    class="crop-layer"
    @pointerdown="onRootDown"
    @pointermove="onPointerMove"
    @pointerup="finishDrag"
    @pointercancel="finishDrag"
  >
    <div v-if="!draft" class="crop-grid grid-full" />
    <div
      v-if="draft"
      class="crop-selection"
      :style="selectionStyle"
      @pointerdown.stop="onMoveDown"
    >
      <div class="crop-grid" />
      <span
        v-for="h in handles"
        :key="h"
        class="crop-handle"
        :class="`handle-${h}`"
        @pointerdown.stop="onHandleDown($event, h)"
      />
    </div>
  </div>
</template>

<style scoped>
.crop-layer {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border-radius: 12px;
  pointer-events: auto;
  touch-action: none;
  cursor: crosshair;
  user-select: none;
}
.crop-grid {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: linear-gradient(
      to right,
      transparent calc(33.33% - 0.5px),
      rgba(255, 255, 255, 0.32) 33.33%,
      transparent calc(33.33% + 0.5px),
      transparent calc(66.66% - 0.5px),
      rgba(255, 255, 255, 0.32) 66.66%,
      transparent calc(66.66% + 0.5px)
    ),
    linear-gradient(
      to bottom,
      transparent calc(33.33% - 0.5px),
      rgba(255, 255, 255, 0.32) 33.33%,
      transparent calc(33.33% + 0.5px),
      transparent calc(66.66% - 0.5px),
      rgba(255, 255, 255, 0.32) 66.66%,
      transparent calc(66.66% + 0.5px)
    );
}
.grid-full {
  opacity: 0.65;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.2);
}
.crop-selection {
  position: absolute;
  border: 1.5px solid rgba(255, 255, 255, 0.92);
  cursor: move;
  box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.45);
}
.crop-selection .crop-grid {
  opacity: 0.8;
}
.crop-handle {
  position: absolute;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #fff;
  border: 1px solid rgba(0, 0, 0, 0.35);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.4);
  transform: translate(-50%, -50%);
}
.handle-nw {
  left: 0;
  top: 0;
  cursor: nwse-resize;
}
.handle-n {
  left: 50%;
  top: 0;
  cursor: ns-resize;
}
.handle-ne {
  left: 100%;
  top: 0;
  cursor: nesw-resize;
}
.handle-e {
  left: 100%;
  top: 50%;
  cursor: ew-resize;
}
.handle-se {
  left: 100%;
  top: 100%;
  cursor: nwse-resize;
}
.handle-s {
  left: 50%;
  top: 100%;
  cursor: ns-resize;
}
.handle-sw {
  left: 0;
  top: 100%;
  cursor: nesw-resize;
}
.handle-w {
  left: 0;
  top: 50%;
  cursor: ew-resize;
}
</style>
