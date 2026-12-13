<script setup lang="ts">
import { computed } from 'vue'
import Icon from '@/components/Icon.vue'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()

const zoomText = computed(() => `${Math.round(store.zoom * 100)}%`)

function pick(src: string, name: string, width: number, height: number) {
  store.setImage({ src, name, width, height })
}

function zoomBy(delta: number) {
  store.zoom = Math.min(2, Math.max(0.4, Math.round((store.zoom + delta) * 10) / 10))
}
</script>

<template>
  <footer class="filmstrip">
    <span class="caption">素材</span>
    <div class="thumbs">
      <button
        v-for="item in store.sampleImages"
        :key="item.id"
        class="thumb"
        :class="{ 'is-active': store.image.src === item.src }"
        :title="item.name"
        @click="pick(item.src, item.name, item.width, item.height)"
      >
        <img :src="item.src" alt="" />
      </button>
    </div>

    <span class="spacer" />

    <div class="zoom">
      <button class="zoom-btn" title="缩小" @click="zoomBy(-0.1)">
        <Icon name="minus" :size="14" />
      </button>
      <span class="zoom-value">{{ zoomText }}</span>
      <button class="zoom-btn" title="放大" @click="zoomBy(0.1)">
        <Icon name="plus" :size="14" />
      </button>
      <button class="chip fit" @click="store.zoom = 1">适配</button>
    </div>
  </footer>
</template>

<style scoped>
.filmstrip {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 74px;
  padding: 0 18px;
  background: var(--panel);
  border-top: 1px solid var(--line-soft);
}
.caption {
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--muted-2);
  text-transform: uppercase;
}
.thumbs {
  display: flex;
  gap: 8px;
}
.thumb {
  width: 56px;
  height: 44px;
  padding: 0;
  border-radius: 7px;
  overflow: hidden;
  border: 1px solid var(--line);
  opacity: 0.7;
  transition: 0.15s;
}
.thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.thumb:hover {
  opacity: 1;
  border-color: #3a4354;
}
.thumb.is-active {
  opacity: 1;
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(124, 92, 255, 0.22);
}
.zoom {
  display: flex;
  align-items: center;
  gap: 4px;
}
.zoom-btn {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 7px;
  color: var(--muted);
  border: 1px solid var(--line);
  background: #151a22;
}
.zoom-btn:hover {
  color: var(--text);
  border-color: #333c4c;
}
.zoom-value {
  min-width: 46px;
  text-align: center;
  font-size: 12px;
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
  font-family: var(--mono);
}
.fit {
  margin-left: 6px;
}
</style>
