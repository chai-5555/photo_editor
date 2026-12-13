<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import type { Histogram } from '@/types'

const props = withDefaults(defineProps<{ data: Histogram | null; height?: number }>(), {
  height: 82,
})

const el = ref<HTMLCanvasElement | null>(null)
let observer: ResizeObserver | null = null

function draw() {
  const canvas = el.value
  if (!canvas) return
  const dpr = window.devicePixelRatio || 1
  const w = canvas.clientWidth || 280
  const h = props.height
  canvas.width = Math.max(1, Math.round(w * dpr))
  canvas.height = Math.max(1, Math.round(h * dpr))
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)

  // 网格
  ctx.strokeStyle = 'rgba(255,255,255,0.05)'
  ctx.lineWidth = 1
  for (let i = 1; i < 4; i++) {
    const x = Math.round((w / 4) * i) + 0.5
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, h)
    ctx.stroke()
  }

  const data = props.data
  if (!data) return

  // 平方根压缩：让暗部/中间调的分布也能看清（峰值处仍然饱和）
  const peak = Math.max(1, data.peak)
  const norm = (v: number) => Math.sqrt(Math.min(1, v / peak))
  const top = 5

  const channels: { arr: number[]; fill: string; stroke: string }[] = [
    { arr: data.r, fill: 'rgba(255,86,96,0.20)', stroke: 'rgba(255,116,126,0.9)' },
    { arr: data.g, fill: 'rgba(52,211,153,0.18)', stroke: 'rgba(88,226,146,0.85)' },
    { arr: data.b, fill: 'rgba(96,156,255,0.22)', stroke: 'rgba(132,180,255,0.9)' },
  ]

  // 先铺填充，再叠描边，避免后画的形状盖住前者的轮廓
  for (const channel of channels) {
    ctx.beginPath()
    ctx.moveTo(0, h)
    for (let i = 0; i < 256; i++) {
      ctx.lineTo((i / 255) * w, h - norm(channel.arr[i]) * (h - top))
    }
    ctx.lineTo(w, h)
    ctx.closePath()
    ctx.fillStyle = channel.fill
    ctx.fill()
  }

  for (const channel of channels) {
    ctx.beginPath()
    for (let i = 0; i < 256; i++) {
      const x = (i / 255) * w
      const y = h - norm(channel.arr[i]) * (h - top)
      if (i === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    }
    ctx.strokeStyle = channel.stroke
    ctx.lineWidth = 1.2
    ctx.stroke()
  }

  ctx.strokeStyle = 'rgba(255,255,255,0.08)'
  ctx.beginPath()
  ctx.moveTo(0, h - 0.5)
  ctx.lineTo(w, h - 0.5)
  ctx.stroke()
}

watch(() => props.data, () => nextTick(draw), { deep: false })

onMounted(() => {
  draw()
  if (!el.value) return
  observer = new ResizeObserver(() => draw())
  observer.observe(el.value)
})

onUnmounted(() => observer?.disconnect())
</script>

<template>
  <canvas ref="el" class="histogram" :style="{ height: `${height}px` }" />
</template>

<style scoped>
.histogram {
  display: block;
  width: 100%;
  border-radius: 10px;
  background: linear-gradient(180deg, #0d1117, #090c11);
  border: 1px solid var(--line-soft);
}
</style>
