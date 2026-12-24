<script setup lang="ts">
import { fitRatio, flipSelection, fullRect, rotateSelection } from '@/utils/crop'
import ToggleRow from '@/components/controls/ToggleRow.vue'
import Icon from '@/components/Icon.vue'
import { cropRatios } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()

function selectRatio(ratio: string) {
  const draft = store.cropDraft
  if (!draft || ratio === draft.ratio) return
  draft.ratio = ratio
  draft.rect = fitRatio(draft.rect ?? fullRect, ratio, store.cropSize, store.originalSize)
}

function resetSelection() {
  if (!store.cropDraft) return
  store.cropDraft.rect = null
  store.cropDraft.ratio = 'free'
}
</script>

<template>
  <div class="pstack">
    <div class="group">
      <div class="size">
        <span class="section-label">裁剪尺寸</span>
        <span class="mono">{{ store.cropPixels[2] }} × {{ store.cropPixels[3] }} px</span>
      </div>
      <template v-if="store.cropDraft">
        <div class="chips">
          <button
            v-for="item in cropRatios"
            :key="item.id"
            class="chip"
            :class="{ 'is-active': store.cropDraft.ratio === item.id }"
            :aria-pressed="store.cropDraft.ratio === item.id"
            @click="selectRatio(item.id)"
          >
            {{ item.label }}
          </button>
        </div>
        <p class="hint">拖动框内移动，拖动边角缩放。<br>切换工具前，请先确认裁剪。</p>
        <div class="row">
          <button class="btn btn-ghost" @click="resetSelection">重置选框</button>
          <button class="btn grow" @click="store.cancelCrop()">取消</button>
          <button class="btn btn-primary grow" @click="store.applyCrop()">确认裁剪</button>
        </div>
      </template>
      <button v-else class="btn btn-primary" @click="store.beginCrop()">
        {{ store.ops.crop.rect ? '继续裁剪' : '开始裁剪' }}
      </button>
      <button
        v-if="store.canRestoreCrop"
        class="btn"
        title="撤销全部裁剪、旋转和镜像，保留其他调整"
        @click="store.restoreFullImage()"
      >恢复完整原图</button>
    </div>

    <template v-if="store.cropDraft">
      <div class="group">
        <span class="section-label">旋转</span>
        <div class="row">
          <button class="btn grow" @click="rotateSelection(store.cropDraft, false)">
            <Icon name="rotate" :size="15" />
            左转 90°
          </button>
          <button class="btn grow" @click="rotateSelection(store.cropDraft, true)">
            <Icon name="rotate" :size="15" class="mirror" />
            右转 90°
          </button>
        </div>
        <div class="rotate-info">
          <span>当前角度</span>
          <span class="mono">{{ store.cropDraft.rotate }}°</span>
        </div>
      </div>

      <div class="group">
        <span class="section-label">镜像</span>
        <ToggleRow
          :model-value="store.cropDraft.flipH"
          label="水平翻转"
          @update:model-value="flipSelection(store.cropDraft, 'flipH')"
        />
        <ToggleRow
          :model-value="store.cropDraft.flipV"
          label="垂直翻转"
          @update:model-value="flipSelection(store.cropDraft, 'flipV')"
        />
      </div>
    </template>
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
.size {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}
.size .mono {
  color: var(--accent-2);
  font-size: 13px;
}
.chips {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 6px;
}
.chip {
  grid-column: span 3;
  justify-content: center;
  padding: 0;
}
.chip:nth-child(-n + 3) {
  grid-column: span 4;
}
.row {
  display: flex;
  gap: 6px;
}
.grow {
  flex: 1;
}
.mirror {
  transform: scaleX(-1);
}
.rotate-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--muted);
}
.mono {
  font-family: var(--mono);
  color: var(--text-2);
}
.hint {
  margin: 0;
  font-size: 12px;
  line-height: 1.65;
  color: var(--text-2);
}
</style>
