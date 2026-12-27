<script setup lang="ts">
import { computed } from 'vue'
import SliderRow from '@/components/controls/SliderRow.vue'
import ToggleRow from '@/components/controls/ToggleRow.vue'
import Icon from '@/components/Icon.vue'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
const hasFaces = computed(() => store.visibleFaces.length > 0 && !store.detecting)
</script>

<template>
  <div class="pstack">
    <div class="detect-card">
      <div class="detect-head">
        <span class="status" :class="{ ok: hasFaces }">
          <span class="status-dot" />
          {{ store.portraitStatus }}
        </span>
        <span class="algo-tag" title="MediaPipe Face Landmarker · 面部轮廓">MediaPipe</span>
      </div>
      <button
        class="btn detect-btn"
        :disabled="store.detecting || !store.backend.enabled || store.backend.status === 'uploading'"
        @click="store.detectFace()"
      >
        <Icon name="scan" :size="15" />
        {{ store.detecting ? '检测中…' : store.ops.portrait.faces.length ? '重新检测' : '检测人脸' }}
      </button>
      <ToggleRow v-model="store.showFaceOutline" label="显示人脸框" hint="仅控制预览中的青色轮廓" />
      <button v-if="store.ops.portrait.faces.length" class="link" @click="store.clearFace()">清除检测结果</button>
    </div>

    <div class="group">
      <span class="section-label">美颜 · 仅人脸区域</span>
      <SliderRow v-model="store.ops.portrait.smooth" label="磨皮" :min="0" :max="100" :disabled="!hasFaces" />
      <SliderRow v-model="store.ops.portrait.whiten" label="美白" :min="0" :max="100" :disabled="!hasFaces" />
      <SliderRow v-model="store.ops.portrait.slim" label="瘦脸" :min="0" :max="100" :disabled="!hasFaces" />
    </div>

    <p class="hint">
      同时调整画面内检测到的所有人脸。裁剪后，只处理脸部中心仍在画面内的人脸。
      正面、清晰、无遮挡的照片更容易检测。
    </p>
  </div>
</template>

<style scoped>
.pstack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.detect-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  border-radius: 12px;
  background: linear-gradient(180deg, #131820, #0f131a);
  border: 1px solid var(--line-soft);
}
.detect-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
}
.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--muted-2);
}
.status.ok {
  color: #71e2a8;
}
.status.ok .status-dot {
  background: #40d684;
  box-shadow: 0 0 8px rgba(64, 214, 132, 0.7);
}
.algo-tag {
  font-family: var(--mono);
  font-size: 9.5px;
  letter-spacing: 0.06em;
  color: var(--muted-2);
  padding: 2px 6px;
  border-radius: 4px;
  background: #0c1016;
  border: 1px solid var(--line-soft);
}
.detect-btn {
  justify-content: center;
  height: 34px;
}
.link {
  align-self: flex-start;
  font-size: 11px;
  color: var(--muted-2);
  padding: 0;
}
.link:hover {
  color: var(--text-2);
}
.group {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.hint {
  margin: 0;
  font-size: 12px;
  line-height: 1.65;
  color: var(--text-2);
}
</style>
