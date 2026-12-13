<script setup lang="ts">
import CurveEditor from '@/components/CurveEditor.vue'
import { curvePresets } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'
import type { CurveChannel, CurvePoint } from '@/types'

const store = useEditorStore()

const channels: { id: CurveChannel; label: string }[] = [
  { id: 'rgb', label: 'RGB' },
  { id: 'r', label: 'R' },
  { id: 'g', label: 'G' },
  { id: 'b', label: 'B' },
]

function onUpdate(points: CurvePoint[]) {
  store.updateCurvePoints(points)
}

function applyPreset(preset: { points: CurvePoint[] }) {
  store.updateCurvePoints(preset.points.map((p) => ({ ...p })))
}

function resetChannel() {
  store.updateCurvePoints([
    { x: 0, y: 0 },
    { x: 1, y: 1 },
  ])
}
</script>

<template>
  <div class="pstack">
    <div class="tabs">
      <button
        v-for="ch in channels"
        :key="ch.id"
        class="tab"
        :class="{ 'is-active': store.ops.curve.channel === ch.id }"
        @click="store.switchCurveChannel(ch.id)"
      >
        {{ ch.label }}
      </button>
      <span class="spacer" />
      <button class="btn btn-ghost reset" @click="resetChannel">归零</button>
    </div>

    <CurveEditor :points="store.activeCurve" :channel="store.ops.curve.channel" @update="onUpdate" />

    <div class="ramp">
      <div class="ramp-row">
        <span class="ramp-label">输入</span>
        <span class="ramp-bar in" />
      </div>
      <div class="ramp-row">
        <span class="ramp-label">输出</span>
        <span class="ramp-bar" :style="{ background: store.lutGradient }" />
      </div>
    </div>

    <div class="group">
      <span class="section-label">预设曲线</span>
      <div class="chips">
        <button v-for="preset in curvePresets" :key="preset.id" class="chip" @click="applyPreset(preset)">
          {{ preset.label }}
        </button>
      </div>
    </div>

    <p class="hint">
      拖动控制点调整映射；空白处点击新增点，右键删除。曲线经 Fritsch–Carlson 单调三次插值后生成 256 项
      LUT，保证灰度映射单调、不过冲。
    </p>
  </div>
</template>

<style scoped>
.pstack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 3px;
  border-radius: 9px;
  background: #0f1319;
  border: 1px solid var(--line-soft);
}
.tab {
  height: 26px;
  padding: 0 12px;
  border-radius: 6px;
  font-size: 12px;
  color: var(--muted);
  font-family: var(--mono);
}
.tab.is-active {
  background: #1f2531;
  color: var(--text);
  box-shadow: inset 0 0 0 1px var(--line);
}
.reset {
  height: 24px;
  font-size: 11px;
  padding: 0 8px;
}
.ramp {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ramp-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ramp-label {
  width: 30px;
  font-size: 10.5px;
  color: var(--muted-2);
}
.ramp-bar {
  flex: 1;
  height: 12px;
  border-radius: 4px;
  border: 1px solid var(--line-soft);
}
.ramp-bar.in {
  background: linear-gradient(90deg, #000, #fff);
}
.group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.hint {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted-2);
}
</style>
