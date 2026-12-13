<script setup lang="ts">
import SliderRow from '@/components/controls/SliderRow.vue'
import ToggleRow from '@/components/controls/ToggleRow.vue'
import { watermarkPositions } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
</script>

<template>
  <div class="pstack">
    <div class="card">
      <div class="card-head">
        <span class="card-title">去雾</span>
        <span class="tag">暗通道先验 DCP</span>
      </div>
      <SliderRow v-model="store.ops.advanced.dehaze" label="去雾强度" :min="0" :max="100" />
      <p class="algo">J = (I − A) / max(t, t₀) + A</p>
      <p class="note">
        估算大气光 A 与透射率 t，用引导滤波细化 t 以去除块效应；0 表示关闭。可与 CLAHE / Retinex
        做对比实验。
      </p>
    </div>

    <div class="card">
      <ToggleRow v-model="store.ops.advanced.watermark.enabled" label="可见水印" hint="不影响主体观感" />
      <input
        v-model="store.ops.advanced.watermark.text"
        class="field"
        :disabled="!store.ops.advanced.watermark.enabled"
        placeholder="水印文字"
      />
      <SliderRow
        v-model="store.ops.advanced.watermark.opacity"
        label="不透明度"
        :min="5"
        :max="80"
        unit="%"
        :disabled="!store.ops.advanced.watermark.enabled"
      />
      <div class="pos-wrap">
        <div class="pos-grid">
          <button
            v-for="pos in watermarkPositions"
            :key="pos.id"
            class="pos"
            :class="{ 'is-active': store.ops.advanced.watermark.position === pos.id }"
            :title="pos.label"
            @click="store.ops.advanced.watermark.position = pos.id"
          />
        </div>
        <span class="pos-label">位置</span>
      </div>
      <p class="note">
        水印由后端用 Pillow 直接写入像素（alpha 混合，按落点局部亮度自适应透明度），预览与导出一致。
        加分项可扩展 DCT 域盲水印。
      </p>
    </div>
  </div>
</template>

<style scoped>
.pstack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 13px;
  border-radius: 12px;
  background: linear-gradient(180deg, #131820, #0f131a);
  border: 1px solid var(--line-soft);
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.card-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text);
}
.tag {
  font-size: 9.5px;
  font-family: var(--mono);
  color: var(--muted-2);
  padding: 2px 6px;
  border-radius: 4px;
  background: #0c1016;
  border: 1px solid var(--line-soft);
}
.algo {
  margin: 0;
  font-family: var(--mono);
  font-size: 10.5px;
  color: #b6a8ff;
  padding: 6px 8px;
  border-radius: 7px;
  background: #0d1016;
  border: 1px solid var(--line-soft);
}
.note {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted-2);
}
.pos-wrap {
  display: flex;
  align-items: center;
  gap: 14px;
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
.pos-label {
  font-size: 11.5px;
  color: var(--text-2);
}
</style>
