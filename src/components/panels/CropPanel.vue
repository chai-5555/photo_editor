<script setup lang="ts">
import ToggleRow from '@/components/controls/ToggleRow.vue'
import Icon from '@/components/Icon.vue'
import { cropRatios } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()

function rotate(deg: number) {
  store.ops.crop.rotate = (((store.ops.crop.rotate + deg) % 360) + 360) % 360
}
</script>

<template>
  <div class="pstack">
    <div class="group">
      <span class="section-label">画幅比例</span>
      <div class="chips">
        <button
          v-for="item in cropRatios"
          :key="item.id"
          class="chip"
          :class="{ 'is-active': store.ops.crop.ratio === item.id }"
          @click="store.ops.crop.ratio = item.id"
        >
          {{ item.label }}
        </button>
      </div>
    </div>

    <div class="group">
      <span class="section-label">旋转</span>
      <div class="row">
        <button class="btn grow" @click="rotate(-90)">
          <Icon name="rotate" :size="15" />
          左转 90°
        </button>
        <button class="btn grow" @click="rotate(90)">
          <Icon name="rotate" :size="15" class="mirror" />
          右转 90°
        </button>
      </div>
      <div class="rotate-info">
        <span>当前角度</span>
        <span class="mono">{{ store.ops.crop.rotate }}°</span>
      </div>
    </div>

    <div class="group">
      <span class="section-label">镜像</span>
      <ToggleRow v-model="store.ops.crop.flipH" label="水平翻转" />
      <ToggleRow v-model="store.ops.crop.flipV" label="垂直翻转" />
    </div>

    <p class="hint">
      旋转走仿射变换 + 反向映射 + 双线性插值；裁剪框坐标以归一化比例保存，导出时按原图分辨率还原。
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
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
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
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted-2);
}
</style>
