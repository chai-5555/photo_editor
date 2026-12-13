<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import type { CurveChannel, CurvePoint } from '@/types'
import { buildInterpolator } from '@/utils/curve'

const props = defineProps<{ points: CurvePoint[]; channel: CurveChannel }>()
const emit = defineEmits<{ update: [CurvePoint[]] }>()

const el = ref<HTMLCanvasElement | null>(null)
const height = 172
let observer: ResizeObserver | null = null
let dragIndex = -1

const channelColor = computed(() => {
  switch (props.channel) {
    case 'r':
      return '#ff6b6b'
    case 'g':
      return '#4ade80'
    case 'b':
      return '#5b8cff'
    default:
      return '#cfc6ff'
  }
})

const sorted = computed(() => [...props.points].sort((a, b) => a.x - b.x))

function draw() {
  const canvas = el.value
  if (!canvas) return
  const dpr = window.devicePixelRatio || 1
  const w = canvas.clientWidth || 280
  const h = height
  canvas.width = Math.max(1, Math.round(w * dpr))
  canvas.height = Math.max(1, Math.round(h * dpr))
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)

  // 网格
  ctx.strokeStyle = 'rgba(255,255,255,0.06)'
  ctx.lineWidth = 1
  for (let i = 1; i < 4; i++) {
    const x = Math.round((w / 4) * i) + 0.5
    const y = Math.round((h / 4) * i) + 0.5
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, h)
    ctx.stroke()
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(w, y)
    ctx.stroke()
  }
  // 对角参考线
  ctx.strokeStyle = 'rgba(255,255,255,0.14)'
  ctx.setLineDash([4, 4])
  ctx.beginPath()
  ctx.moveTo(0, h)
  ctx.lineTo(w, 0)
  ctx.stroke()
  ctx.setLineDash([])

  // 曲线
  const interpolate = buildInterpolator(props.points)
  const color = channelColor.value
  ctx.strokeStyle = color
  ctx.lineWidth = 2
  ctx.shadowColor = color
  ctx.shadowBlur = 8
  ctx.beginPath()
  for (let i = 0; i <= 96; i++) {
    const t = i / 96
    const x = t * w
    const y = h - Math.min(1, Math.max(0, interpolate(t))) * h
    if (i === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  }
  ctx.stroke()
  ctx.shadowBlur = 0

  // 控制点
  for (const p of sorted.value) {
    const x = p.x * w
    const y = h - p.y * h
    ctx.beginPath()
    ctx.arc(x, y, 4.5, 0, Math.PI * 2)
    ctx.fillStyle = '#0b0e13'
    ctx.fill()
    ctx.lineWidth = 2
    ctx.strokeStyle = color
    ctx.stroke()
  }
}

function localPoint(event: PointerEvent) {
  const canvas = el.value
  if (!canvas) return null
  const rect = canvas.getBoundingClientRect()
  return {
    x: Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
    y: Math.min(1, Math.max(0, 1 - (event.clientY - rect.top) / rect.height)),
    px: event.clientX - rect.left,
    py: event.clientY - rect.top,
    w: rect.width,
    h: rect.height,
  }
}

function onPointerDown(event: PointerEvent) {
  const p = localPoint(event)
  if (!p) return
  const list = sorted.value
  let nearest = -1
  let best = 18
  list.forEach((point, index) => {
    const dx = point.x * p.w - p.px
    const dy = (1 - point.y) * p.h - p.py
    const dist = Math.hypot(dx, dy)
    if (dist < best) {
      best = dist
      nearest = index
    }
  })

  if (nearest === -1) {
    list.push({ x: p.x, y: p.y })
    list.sort((a, b) => a.x - b.x)
    nearest = list.findIndex((point) => point.x === p.x && point.y === p.y)
  }

  dragIndex = nearest
  ;(event.target as HTMLElement).setPointerCapture(event.pointerId)
  emit('update', list.map((point) => ({ ...point })))
}

function onPointerMove(event: PointerEvent) {
  if (dragIndex < 0) return
  const p = localPoint(event)
  if (!p) return
  const list = sorted.value.map((point) => ({ ...point }))
  const index = dragIndex
  const isFirst = index === 0
  const isLast = index === list.length - 1

  let x = p.x
  if (isFirst) x = 0
  else if (isLast) x = 1
  else {
    const left = list[index - 1].x + 0.015
    const right = list[index + 1].x - 0.015
    x = Math.min(right, Math.max(left, x))
  }

  list[index] = { x, y: p.y }
  emit('update', list)
}

function onPointerUp() {
  dragIndex = -1
}

function onContextMenu(event: MouseEvent) {
  event.preventDefault()
  const p = localPoint(event as unknown as PointerEvent)
  if (!p) return
  const list = sorted.value
  const index = list.findIndex(
    (point) => Math.hypot(point.x * p.w - p.px, (1 - point.y) * p.h - p.py) < 16,
  )
  if (index <= 0 || index === list.length - 1) return
  list.splice(index, 1)
  emit('update', list.map((point) => ({ ...point })))
}

watch(() => [props.points, props.channel], () => draw(), { deep: true })

onMounted(() => {
  draw()
  if (!el.value) return
  observer = new ResizeObserver(() => draw())
  observer.observe(el.value)
})

onUnmounted(() => observer?.disconnect())
</script>

<template>
  <canvas
    ref="el"
    class="curve-editor"
    :style="{ height: `${height}px` }"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @contextmenu="onContextMenu"
  />
</template>

<style scoped>
.curve-editor {
  display: block;
  width: 100%;
  border-radius: 10px;
  background: linear-gradient(180deg, #0d1117, #090c11);
  border: 1px solid var(--line-soft);
  touch-action: none;
  cursor: crosshair;
}
</style>
