<script setup lang="ts">
import SliderRow from '@/components/controls/SliderRow.vue'
import HistogramChart from '@/components/HistogramChart.vue'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
</script>

<template>
  <div class="pstack">
    <div class="histo">
      <div class="histo-head">
        <span class="section-label">直方图</span>
        <span class="legend-note">{{ store.backendActive ? '后端统计' : '320px 降采样统计' }}</span>
      </div>
      <HistogramChart :data="store.histogram" :height="78" />
      <div class="legend">
        <span class="dot r" />R
        <span class="dot g" />G
        <span class="dot b" />B
        <span class="spacer" />
        <span class="legend-note">Y 轴 √ 压缩，暗部可见</span>
      </div>
    </div>

    <div class="group">
      <span class="section-label">光影</span>
      <SliderRow v-model="store.ops.basic.exposure" label="曝光" />
      <SliderRow v-model="store.ops.basic.brightness" label="亮度" />
      <SliderRow v-model="store.ops.basic.contrast" label="对比度" />
      <SliderRow v-model="store.ops.basic.highlights" label="高光" />
      <SliderRow v-model="store.ops.basic.shadows" label="阴影" />
    </div>

    <div class="group">
      <span class="section-label">色彩</span>
      <SliderRow v-model="store.ops.basic.saturation" label="饱和度" />
      <SliderRow v-model="store.ops.basic.vibrance" label="鲜艳度" />
    </div>

    <p class="hint">高光 / 阴影与曲线共用同一张 256 级 LUT，保证色调映射连续不跳变。</p>
  </div>
</template>

<style scoped>
.pstack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.histo {
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.histo-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.legend {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  color: var(--muted-2);
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}
.dot.r {
  background: #ff5c66;
}
.dot.g {
  background: #40d684;
  margin-left: 6px;
}
.dot.b {
  background: #609cff;
  margin-left: 6px;
}
.legend-note {
  font-size: 10px;
}
.group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.group .section-label {
  margin-bottom: -2px;
}
.hint {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted-2);
}
</style>
