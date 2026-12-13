<script setup lang="ts">
import SliderRow from '@/components/controls/SliderRow.vue'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
</script>

<template>
  <div class="pstack">
    <div class="group">
      <span class="section-label">锐化 · USM</span>
      <SliderRow v-model="store.ops.detail.sharpen" label="锐化" :min="0" :max="100" />
      <p class="algo">out = src + amount × (src − GaussianBlur(src))</p>
    </div>

    <div class="group">
      <span class="section-label">平滑 · 保边滤波</span>
      <SliderRow v-model="store.ops.detail.denoise" label="降噪 / 平滑" :min="0" :max="100" />
      <SliderRow v-model="store.ops.detail.clarity" label="清晰度" />
      <p class="algo">双边滤波 / 导向滤波：在保留边缘的前提下抑制高频噪声</p>
    </div>

    <p class="hint">
      后端实现：可分离高斯 + USM 锐化、自导向滤波降噪（O(N)）、积分图盒式滤波做局部对比。
      勾选后由 FastAPI 管线计算，预览与导出一致。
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
.algo {
  margin: 0;
  font-family: var(--mono);
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
  padding: 7px 9px;
  border-radius: 8px;
  background: #0e1218;
  border: 1px solid var(--line-soft);
}
.hint {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted-2);
}
</style>
