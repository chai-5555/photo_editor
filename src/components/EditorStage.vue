<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import CropOverlay from '@/components/CropOverlay.vue'
import { fullRect } from '@/utils/crop'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
const canvasEl = ref<HTMLElement | null>(null)
const imgEl = ref<HTMLImageElement | null>(null)
const size = reactive({ w: 760, h: 520 })
let observer: ResizeObserver | null = null

onMounted(() => {
  if (!canvasEl.value) return
  observer = new ResizeObserver((entries) => {
    const rect = entries[0].contentRect
    size.w = rect.width
    size.h = rect.height
  })
  observer.observe(canvasEl.value)
})

onUnmounted(() => observer?.disconnect())

const frameSize = computed(() => {
  const ar = store.frameAspect || 1.5
  const maxW = Math.max(160, size.w - 64)
  const maxH = Math.max(120, size.h - 56)
  let w = maxW
  let h = w / ar
  if (h > maxH) {
    h = maxH
    w = h * ar
  }
  const scale = store.zoom
  return { width: Math.max(1, Math.round(w * scale)), height: Math.max(1, Math.round(h * scale)) }
})
const frameStyle = computed(() => ({
  width: frameSize.value.width + 'px', height: frameSize.value.height + 'px',
}))

// 等待后端或离线时，按同一选区定位原图。旋转前的图片宽高在 90° 时对调。
const photoStyle = computed(() => {
  if (store.backendActive || store.showOriginal) return {}
  const { rotate, flipH, flipV, rect } = store.previewCrop
  const [x, y, w, h] = rect ?? fullRect
  const width = frameSize.value.width / w
  const height = frameSize.value.height / h
  return {
    width: (rotate % 180 ? height : width) + 'px',
    height: (rotate % 180 ? width : height) + 'px',
    left: (0.5 - x) * width + 'px',
    top: (0.5 - y) * height + 'px',
    transform: `translate(-50%, -50%) scale(${flipH ? -1 : 1}, ${flipV ? -1 : 1}) rotate(${rotate}deg)`,
  }
})

const baseSrc = computed(() => {
  if (store.showOriginal) return store.image.src
  return store.backendActive ? store.backend.renderUrl || store.image.src : store.image.src
})

const baseStyle = computed(() => ({
  filter: store.showOriginal
    ? 'none'
    : store.backendActive
      ? store.overlayFilter
      : store.previewFilter,
}))

function onImageLoad() {
  // 后端预览图是降采样后的结果，不能用它覆盖原图尺寸
  if (store.backendActive) return
  const el = imgEl.value
  if (!el) return
  store.image.width = el.naturalWidth
  store.image.height = el.naturalHeight
  store.refreshHistogramFrom(el)
}

let histogramTimer: ReturnType<typeof setTimeout> | null = null
watch(
  [() => store.previewFilter, () => store.previewTone, () => store.lightExponent],
  () => {
    if (histogramTimer) clearTimeout(histogramTimer)
    histogramTimer = setTimeout(() => {
      if (imgEl.value && !store.backendActive) store.refreshHistogramFrom(imgEl.value)
    }, 120)
  },
)

const watermark = computed(() => store.ops.advanced.watermark)
const textOps = computed(() => store.ops.text)
const faceBox = computed(() => store.ops.advanced.faceBox)
</script>

<template>
  <section class="stage">
    <div ref="canvasEl" class="canvas">
      <div class="frame" :style="frameStyle">
        <div class="photo" :style="photoStyle">
          <img
            ref="imgEl"
            class="layer base"
            :src="baseSrc"
            alt=""
            draggable="false"
            :style="baseStyle"
            @load="onImageLoad"
          />

          <img
            v-if="store.faceLayerStyle && !store.showOriginal"
            class="layer base"
            :src="baseSrc"
            alt=""
            draggable="false"
            :style="store.faceLayerStyle"
          />

          <div class="layer tint" :style="store.temperatureLayer" />
          <div class="layer tint" :style="store.tintLayer" />

          <div
            v-if="watermark.enabled && !store.backendActive"
            class="layer watermark"
            :style="store.watermarkStyle"
          >
            {{ watermark.text }}
          </div>

          <div v-if="textOps.enabled && !store.backendActive" class="layer caption" :style="store.textStyle">
            {{ textOps.content }}
          </div>

          <div
            v-if="faceBox && store.ops.portrait.showBox && store.tool === 'portrait'"
            class="face-box"
            :style="store.faceBoxStyle"
          >
            <span class="face-tag">face 0.97</span>
          </div>
        </div>
        <CropOverlay v-if="store.cropDraft && !store.showOriginal" :key="store.image.src" />
      </div>
    </div>

    <div v-if="store.showOriginal" class="badge-original">原图</div>
    <div class="stage-hint">
      {{
        store.backendActive
          ? `后端渲染 · ${store.backend.width}×${store.backend.height} 预览${
              store.backend.applied.length ? ' · ' + store.backend.applied.join(' → ') : ' · 原图'
            }`
          : '前端模拟预览 · CSS / SVG 近似'
      }}
    </div>
  </section>
</template>

<style scoped>
.stage {
  position: relative;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: radial-gradient(120% 90% at 50% 0%, #141922 0%, #0a0c10 58%, #08090c 100%);
}
.canvas {
  position: relative;
  flex: 1;
  min-height: 0;
  display: grid;
  place-items: safe center;
  overflow: auto;
  background-image: radial-gradient(circle at 1px 1px, rgba(255, 255, 255, 0.05) 1px, transparent 0);
  background-size: 22px 22px;
}
.frame {
  position: relative;
  overflow: hidden;
  background: #06080b;
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.65), 0 0 0 1px rgba(255, 255, 255, 0.07);
}
.photo {
  position: absolute;
  inset: 0;
  transform-origin: center center;
}
.layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}
.base {
  object-fit: fill;
  display: block;
  user-select: none;
}
.tint {
  mix-blend-mode: soft-light;
  pointer-events: none;
}
.watermark {
  display: flex;
  align-items: flex-end;
  padding: 0;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: #fff;
  text-shadow: 0 1px 6px rgba(0, 0, 0, 0.55);
  white-space: nowrap;
  pointer-events: none;
  width: auto;
  height: auto;
  inset: auto;
  right: 16px;
  bottom: 14px;
}
.caption {
  display: flex;
  align-items: flex-end;
  font-weight: 700;
  letter-spacing: 0.01em;
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.5);
  white-space: nowrap;
  pointer-events: none;
  width: auto;
  height: auto;
  inset: auto;
  right: 20px;
  bottom: 18px;
}
.face-box {
  position: absolute;
  border: 1.5px dashed rgba(34, 211, 238, 0.85);
  border-radius: 42% 42% 46% 46%;
  box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.06);
  pointer-events: none;
}
.face-tag {
  position: absolute;
  top: -22px;
  left: 0;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(34, 211, 238, 0.92);
  color: #04222a;
  font-size: 10px;
  font-weight: 700;
  font-family: var(--mono);
  white-space: nowrap;
}
.badge-original {
  position: absolute;
  top: 16px;
  left: 18px;
  padding: 3px 9px;
  border-radius: 99px;
  background: rgba(0, 0, 0, 0.55);
  border: 1px solid rgba(255, 255, 255, 0.16);
  color: #fff;
  font-size: 11px;
  letter-spacing: 0.08em;
  backdrop-filter: blur(6px);
}
.stage-hint {
  position: absolute;
  left: 18px;
  bottom: 14px;
  font-size: 10.5px;
  color: var(--muted-2);
  letter-spacing: 0.02em;
  pointer-events: none;
}
</style>
