<script setup lang="ts">
import { computed } from 'vue'
import SliderRow from '@/components/controls/SliderRow.vue'
import { filterPresets } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()

const filterStrength = computed(() => store.ops.color.filterStrength)

function setFilterStrength(value: number) {
  store.ops.color.filterStrength = value
}

const activePreset = computed(() => store.ops.color.filterId)

function pickFilter(id: string) {
  store.ops.color.filterId = id
}
</script>

<template>
  <div class="pstack">
    <div class="group">
      <span class="section-label">白平衡</span>
      <SliderRow v-model="store.ops.color.temperature" label="色温" hint="左冷右暖" />
      <SliderRow v-model="store.ops.color.tint" label="色调" hint="左绿右洋红" />
      <button class="btn eyedropper" @click="store.toast('演示版：白点取样由后端在 LAB 空间完成')">
        自动白平衡（灰世界）
      </button>
    </div>

    <div class="group">
      <span class="section-label">预设滤镜</span>
      <div class="filter-grid">
        <button
          v-for="preset in filterPresets"
          :key="preset.id"
          class="filter"
          :class="{ 'is-active': activePreset === preset.id }"
          @click="pickFilter(preset.id)"
        >
          <span
            class="swatch"
            :style="{
              backgroundImage: `url(${store.image.src})`,
              filter: preset.id === 'none' ? 'none' : preset.css(1),
            }"
          />
          <span class="name">{{ preset.label }}</span>
        </button>
      </div>
      <SliderRow
        :model-value="filterStrength"
        label="滤镜强度"
        :min="0"
        :max="100"
        :disabled="activePreset === 'none'"
        unit="%"
        @update:model-value="setFilterStrength"
      />
    </div>

    <p class="hint">
      滤镜由后端实现为一组基础变换的参数组合（色温偏移 / 饱和度 / 对比度 / 黑位抬升），
      参数表见 <code>backend/app/pipeline/stages/color.py</code>。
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
.eyedropper {
  height: 30px;
  font-size: 12px;
}
.filter-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}
.filter {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 0;
  background: none;
}
.swatch {
  width: 100%;
  aspect-ratio: 1;
  border-radius: 8px;
  background-size: cover;
  background-position: center;
  border: 1px solid var(--line);
  transition: 0.15s;
}
.filter:hover .swatch {
  border-color: #3f4a5c;
}
.filter.is-active .swatch {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(124, 92, 255, 0.25);
}
.name {
  font-size: 10.5px;
  color: var(--muted);
}
.filter.is-active .name {
  color: var(--text-2);
}
.hint {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted-2);
}
</style>
