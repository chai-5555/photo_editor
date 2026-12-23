<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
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

const frameStyle = computed(() => {
  const ar = store.frameAspect || 1.5
  const maxW = Math.max(160, size.w - 64)
  const maxH = Math.max(120, size.h - 56)
  let w = maxW
  let h = w / ar
  if (h > maxH) {
    h = maxH
    w = h * ar
  }
  return {
    width: `${Math.round(w)}px`,
    height: `${Math.round(h)}px`,
    transform: `scale(${store.zoom})`,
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
        <div class="photo" :style="{ transform: store.photoTransform }">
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

          <div v-if="store.tool === 'crop'" class="crop-grid" />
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
  place-items: center;
  overflow: hidden;
  background-image: radial-gradient(circle at 1px 1px, rgba(255, 255, 255, 0.05) 1px, transparent 0);
  background-size: 22px 22px;
}
.frame {
  position: relative;
  overflow: hidden;
  border-radius: 12px;
  background: #06080b;
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.65), 0 0 0 1px rgba(255, 255, 255, 0.07);
  transition: width 0.18s ease, height 0.18s ease, transform 0.18s ease;
}
.photo {
  position: absolute;
  inset: 0;
  transition: transform 0.2s ease;
  transform-origin: center center;
}
.layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}
.base {
  object-fit: cover;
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
.crop-grid {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: linear-gradient(
      to right,
      transparent calc(33.33% - 0.5px),
      rgba(255, 255, 255, 0.35) 33.33%,
      transparent calc(33.33% + 0.5px),
      transparent calc(66.66% - 0.5px),
      rgba(255, 255, 255, 0.35) 66.66%,
      transparent calc(66.66% + 0.5px)
    ),
    linear-gradient(
      to bottom,
      transparent calc(33.33% - 0.5px),
      rgba(255, 255, 255, 0.35) 33.33%,
      transparent calc(33.33% + 0.5px),
      transparent calc(66.66% - 0.5px),
      rgba(255, 255, 255, 0.35) 66.66%,
      transparent calc(66.66% + 0.5px)
    );
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.25);
  border-radius: 12px;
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
