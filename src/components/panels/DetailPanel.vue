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
      演示版用 CSS / SVG 滤镜近似呈现；正式版由后端 numpy 实现卷积核，支持半径与阈值参数，并可在报告中给出
      运行耗时与 PSNR 对比。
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
