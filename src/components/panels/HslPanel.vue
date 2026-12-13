<script setup lang="ts">
import { computed } from 'vue'
import SliderRow from '@/components/controls/SliderRow.vue'
import { hslRanges } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
const rangeId = computed(() => store.ops.hsl.range)

const hue = computed(() => store.ops.hsl.hue[rangeId.value] ?? 0)
const saturation = computed(() => store.ops.hsl.saturation[rangeId.value] ?? 0)
const luminance = computed(() => store.ops.hsl.luminance[rangeId.value] ?? 0)

function setHue(value: number) {
  store.ops.hsl.hue[rangeId.value] = value
}
function setSaturation(value: number) {
  store.ops.hsl.saturation[rangeId.value] = value
}
function setLuminance(value: number) {
  store.ops.hsl.luminance[rangeId.value] = value
}
</script>

<template>
  <div class="pstack">
    <div class="group">
      <span class="section-label">色相区间</span>
      <div class="bands">
        <button
          v-for="item in hslRanges"
          :key="item.id"
          class="band"
          :class="{ 'is-active': rangeId === item.id }"
          @click="store.ops.hsl.range = item.id"
        >
          <span class="swatch" :style="{ background: item.color }" />
          {{ item.label }}
        </button>
      </div>
    </div>

    <div class="huebar" />

    <div class="group">
      <span class="section-label">{{ hslRanges.find((r) => r.id === rangeId)?.label }}色调整</span>
      <SliderRow :model-value="hue" label="色相" :min="-180" :max="180" unit="°" @update:model-value="setHue" />
      <SliderRow :model-value="saturation" label="饱和度" @update:model-value="setSaturation" />
      <SliderRow :model-value="luminance" label="明度" @update:model-value="setLuminance" />
    </div>

    <p class="hint">
      由后端在 HSV 空间对指定色相区间做余弦窗加权（半宽 45°），相邻区间平滑过渡，
      调色时不会产生色带。色相单位为度，饱和度 / 明度为百分比。
    </p>
  </div>
</template>

<style scoped>
.pstack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.group {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.bands {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
}
.band {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 30px;
  border-radius: 8px;
  background: #141920;
  border: 1px solid var(--line-soft);
  color: var(--muted);
  font-size: 11.5px;
}
.band:hover {
  color: var(--text-2);
  border-color: var(--line);
}
.band.is-active {
  color: var(--text);
  border-color: var(--accent-line);
  background: var(--accent-soft);
}
.swatch {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex: none;
}
.huebar {
  height: 8px;
  border-radius: 99px;
  background: linear-gradient(
    90deg,
    #ff5a5a,
    #ff9a3c,
    #ffd23c,
    #4ade80,
    #22d3ee,
    #5b8cff,
    #a78bfa,
    #f472b6,
    #ff5a5a
  );
  opacity: 0.85;
}
.hint {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted-2);
}
</style>
