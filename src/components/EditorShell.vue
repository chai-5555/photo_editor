<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, type Component } from 'vue'
import EditorStage from '@/components/EditorStage.vue'
import Filmstrip from '@/components/Filmstrip.vue'
import Icon from '@/components/Icon.vue'
import ToolRail from '@/components/ToolRail.vue'
import TopBar from '@/components/TopBar.vue'
import AdjustPanel from '@/components/panels/AdjustPanel.vue'
import AdvancedPanel from '@/components/panels/AdvancedPanel.vue'
import ColorPanel from '@/components/panels/ColorPanel.vue'
import CropPanel from '@/components/panels/CropPanel.vue'
import CurvePanel from '@/components/panels/CurvePanel.vue'
import DetailPanel from '@/components/panels/DetailPanel.vue'
import HslPanel from '@/components/panels/HslPanel.vue'
import PortraitPanel from '@/components/panels/PortraitPanel.vue'
import TextPanel from '@/components/panels/TextPanel.vue'
import { tools } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'
import type { ToolId } from '@/types'

const store = useEditorStore()

const panelMap: Record<ToolId, Component> = {
  crop: CropPanel,
  adjust: AdjustPanel,
  curve: CurvePanel,
  hsl: HslPanel,
  color: ColorPanel,
  detail: DetailPanel,
  portrait: PortraitPanel,
  text: TextPanel,
  advanced: AdvancedPanel,
}

const activeTool = computed(() => tools.find((item) => item.id === store.tool) ?? tools[1])
const activePanel = computed(() => panelMap[store.tool])

const exportFormat = ref('JPEG')
const exportSize = ref('原始尺寸')
const exportQuality = ref(92)
const exporting = ref(false)

async function runExport() {
  if (exporting.value) return
  const format = exportFormat.value.toLowerCase()
  const ext = format === 'jpeg' ? 'jpg' : format
  const maxSize = exportSize.value === '原始尺寸' ? null : Number(exportSize.value.replace(/\D/g, '')) || null

  exporting.value = true
  try {
    const blob = await store.exportProcessed({
      format,
      quality: exportQuality.value,
      maxSize,
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `photolab-${Date.now()}.${ext}`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
    store.exportOpen = false
    store.toast('已导出全分辨率图片')
  } catch (error) {
    store.toast(`导出失败：${error instanceof Error ? error.message : String(error)}`)
  } finally {
    exporting.value = false
  }
}

function onKeydown(event: KeyboardEvent) {
  const mod = event.ctrlKey || event.metaKey
  if (mod && event.key.toLowerCase() === 'z') {
    event.preventDefault()
    if (event.shiftKey) store.redo()
    else store.undo()
  }
  if (event.key === 'Escape') {
    if (store.exportOpen) store.exportOpen = false
    else store.cancelCrop()
  }
}

onMounted(() => {
  store.startSession()
  window.addEventListener('keydown', onKeydown)
})
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="app">
    <TopBar />

    <div class="workspace">
      <ToolRail class="rail" />
      <EditorStage class="stage" />
      <Filmstrip class="filmstrip" />

      <aside class="panel">
        <header class="panel-head">
          <div class="panel-title">
            <h2>{{ activeTool.label }}</h2>
            <p>{{ activeTool.desc }}</p>
          </div>
          <button class="btn btn-ghost btn-icon" title="重置当前面板" @click="store.resetTool(activeTool.id)">
            <Icon name="reset" :size="15" />
          </button>
        </header>
        <div class="panel-body">
          <component :is="activePanel" />
        </div>
      </aside>
    </div>

    <svg class="svg-defs" width="0" height="0" aria-hidden="true">
      <defs>
        <filter id="linearToneFilter" color-interpolation-filters="sRGB">
          <feComponentTransfer>
            <feFuncR type="linear" v-bind="store.previewTone" />
            <feFuncG type="linear" v-bind="store.previewTone" />
            <feFuncB type="linear" v-bind="store.previewTone" />
          </feComponentTransfer>
          <feComponentTransfer v-if="store.ops.basic.light !== 0">
            <feFuncR type="gamma" :exponent="store.lightExponent" />
            <feFuncG type="gamma" :exponent="store.lightExponent" />
            <feFuncB type="gamma" :exponent="store.lightExponent" />
          </feComponentTransfer>
        </filter>
        <filter id="toneFilter" color-interpolation-filters="sRGB">
          <feComponentTransfer>
            <feFuncR type="table" :tableValues="store.lutTable" />
            <feFuncG type="table" :tableValues="store.lutTable" />
            <feFuncB type="table" :tableValues="store.lutTable" />
          </feComponentTransfer>
        </filter>
        <filter id="sharpenFilter" color-interpolation-filters="sRGB">
          <feGaussianBlur in="SourceGraphic" :stdDeviation="store.sharpenSigma" result="blurred" />
          <feComposite
            in="SourceGraphic"
            in2="blurred"
            operator="arithmetic"
            k1="0"
            :k2="1 + store.sharpenAmount"
            :k3="-store.sharpenAmount"
            k4="0"
          />
        </filter>
      </defs>
    </svg>

    <div class="toasts">
      <TransitionGroup name="fade">
        <div v-for="item in store.toasts" :key="item.id" class="toast">{{ item.text }}</div>
      </TransitionGroup>
    </div>

    <Transition name="fade">
      <div v-if="store.exportOpen" class="modal-mask" @click.self="store.exportOpen = false">
        <div class="modal">
          <h3>导出图片</h3>
          <div class="opt">
            <span class="opt-label">格式</span>
            <div class="chips">
              <button
                v-for="format in ['JPEG', 'PNG', 'WebP']"
                :key="format"
                class="chip"
                :class="{ 'is-active': exportFormat === format }"
                @click="exportFormat = format"
              >
                {{ format }}
              </button>
            </div>
          </div>
          <div class="opt">
            <span class="opt-label">尺寸</span>
            <div class="chips">
              <button
                v-for="size in ['原始尺寸', '长边 2048', '长边 1080']"
                :key="size"
                class="chip"
                :class="{ 'is-active': exportSize === size }"
                @click="exportSize = size"
              >
                {{ size }}
              </button>
            </div>
          </div>
          <div class="opt">
            <span class="opt-label">质量</span>
            <div class="quality">
              <input v-model.number="exportQuality" type="range" min="60" max="100" :style="{ '--p': `${(exportQuality - 60) / 40 * 100}%` }" />
              <span class="quality-value">{{ exportQuality }}</span>
            </div>
          </div>
          <p class="modal-note">
            {{
              store.backend.enabled
                ? '由后端按原始分辨率重算像素管线后输出，与预览参数一致。'
                : '后端未连接：当前仅演示界面，导出不会真正生成文件。'
            }}
          </p>
          <div class="modal-actions">
            <button class="btn" @click="store.exportOpen = false">取消</button>
            <button class="btn btn-primary" :disabled="exporting" @click="runExport">
              <Icon name="download" :size="15" />
              {{ exporting ? '导出中…' : '导出' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  height: 100dvh;
  overflow: hidden;
}
.workspace {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 76px minmax(0, 1fr) 350px;
  grid-template-rows: minmax(0, 1fr) 74px;
}
.rail {
  grid-row: 1 / 3;
  grid-column: 1;
}
.stage {
  grid-row: 1;
  grid-column: 2;
}
.filmstrip {
  grid-row: 2;
  grid-column: 2;
}
.panel {
  grid-row: 1 / 3;
  grid-column: 3;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--panel);
  border-left: 1px solid var(--line-soft);
}
.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: 16px 16px 13px;
  border-bottom: 1px solid var(--line-soft);
}
.panel-title h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  letter-spacing: 0.01em;
}
.panel-title p {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--muted-2);
}
.panel-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 16px 28px;
}
.svg-defs {
  position: absolute;
  width: 0;
  height: 0;
  overflow: hidden;
}
.toasts {
  position: fixed;
  left: 50%;
  bottom: 96px;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  z-index: 40;
  pointer-events: none;
}
.toast {
  padding: 8px 14px;
  border-radius: 10px;
  background: rgba(24, 29, 38, 0.94);
  border: 1px solid var(--line);
  color: var(--text-2);
  font-size: 12px;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(10px);
}
.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(4, 6, 9, 0.62);
  backdrop-filter: blur(4px);
  display: grid;
  place-items: center;
  z-index: 50;
}
.modal {
  width: 396px;
  padding: 20px;
  border-radius: 16px;
  background: var(--panel-2);
  border: 1px solid var(--line);
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.6);
}
.modal h3 {
  margin: 0 0 16px;
  font-size: 15px;
  font-weight: 650;
}
.opt {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.opt-label {
  width: 40px;
  font-size: 12px;
  color: var(--muted);
  flex: none;
}
.chips {
  display: flex;
  gap: 6px;
}
.quality {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 10px;
}
.quality-value {
  width: 28px;
  text-align: right;
  font-size: 12px;
  font-family: var(--mono);
  color: var(--text-2);
}
.modal-note {
  margin: 6px 0 16px;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted-2);
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
