<script setup lang="ts">
import SliderRow from '@/components/controls/SliderRow.vue'
import ToggleRow from '@/components/controls/ToggleRow.vue'
import { watermarkPositions } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()

const colors = ['#ffffff', '#ffe9a8', '#ffd1dc', '#b8e6ff', '#1b1f26']
</script>

<template>
  <div class="pstack">
    <ToggleRow v-model="store.ops.text.enabled" label="文字图层" hint="叠加在画面之上，不改变像素" />

    <div class="group">
      <span class="section-label">内容</span>
      <textarea v-model="store.ops.text.content" class="field textarea" rows="2" :disabled="!store.ops.text.enabled" />
    </div>

    <div class="group">
      <span class="section-label">字号与不透明度</span>
      <SliderRow v-model="store.ops.text.size" label="字号" :min="12" :max="160" unit="px" :disabled="!store.ops.text.enabled" />
      <SliderRow v-model="store.ops.text.opacity" label="不透明度" :min="10" :max="100" unit="%" :disabled="!store.ops.text.enabled" />
    </div>

    <div class="group">
      <span class="section-label">颜色</span>
      <div class="colors">
        <button
          v-for="color in colors"
          :key="color"
          class="color"
          :class="{ 'is-active': store.ops.text.color === color }"
          :style="{ background: color }"
          @click="store.ops.text.color = color"
        />
      </div>
    </div>

    <div class="group">
      <span class="section-label">位置</span>
      <div class="pos-grid">
        <button
          v-for="pos in watermarkPositions"
          :key="pos.id"
          class="pos"
          :class="{ 'is-active': store.ops.text.position === pos.id }"
          :title="pos.label"
          @click="store.ops.text.position = pos.id"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.pstack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.textarea {
  height: auto;
  min-height: 54px;
  padding: 7px 9px;
  resize: none;
  line-height: 1.5;
}
.colors {
  display: flex;
  gap: 8px;
}
.color {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.25);
  transition: 0.15s;
}
.color.is-active {
  box-shadow: 0 0 0 2px var(--accent);
}
.pos-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 5px;
  width: 108px;
}
.pos {
  height: 24px;
  border-radius: 6px;
  background: #1a2029;
  border: 1px solid #2c3442;
  transition: 0.15s;
}
.pos:hover {
  border-color: #3d4759;
}
.pos.is-active {
  background: var(--accent-soft);
  border-color: var(--accent-line);
  box-shadow: 0 0 0 1px rgba(124, 92, 255, 0.25);
}
</style>
