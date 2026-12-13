<script setup lang="ts">
import Icon from '@/components/Icon.vue'
import { tools } from '@/data/presets'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
</script>

<template>
  <nav class="rail">
    <button
      v-for="(item, index) in tools"
      :key="item.id"
      class="rail-item"
      :class="{ 'is-active': store.tool === item.id, 'has-gap': index === 6 }"
      @click="store.setTool(item.id)"
    >
      <Icon :name="item.icon" :size="19" />
      <span>{{ item.label }}</span>
    </button>

    <span class="spacer" />

    <button class="rail-item rail-reset" title="恢复全部参数" @click="store.resetAll()">
      <Icon name="reset" :size="17" />
      <span>重置</span>
    </button>
  </nav>
</template>

<style scoped>
.rail {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 2px;
  padding: 12px 8px;
  background: var(--panel);
  border-right: 1px solid var(--line-soft);
}
.rail-item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 56px;
  border-radius: var(--radius-sm);
  color: var(--muted);
  font-size: 10.5px;
  transition: color 0.15s, background 0.15s;
}
.rail-item.has-gap {
  margin-top: 14px;
}
.rail-item.has-gap::before {
  content: '';
  position: absolute;
  top: -8px;
  left: 12px;
  right: 12px;
  height: 1px;
  background: var(--line-soft);
}
.rail-item:hover {
  color: var(--text-2);
  background: #171c24;
}
.rail-item.is-active {
  color: #cfc6ff;
  background: var(--accent-soft);
}
.rail-item.is-active::after {
  content: '';
  position: absolute;
  left: -8px;
  top: 16px;
  bottom: 16px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: linear-gradient(180deg, #8b6dff, #4f8dff);
}
.rail-reset {
  height: 46px;
  color: var(--muted-2);
}
</style>
