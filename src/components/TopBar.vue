<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import { useAuthStore } from '@/stores/auth'
import { useEditorStore } from '@/stores/editor'

const store = useEditorStore()
const auth = useAuthStore()
const fileInput = ref<HTMLInputElement>()

const megapixels = computed(() => {
  const pixels = store.image.width * store.image.height
  return (pixels / 1_000_000).toFixed(1)
})

function pickFile() {
  fileInput.value?.click()
}

function onFileChange(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  store.loadImage(URL.createObjectURL(file), file.name)
  store.toast(`已载入 ${file.name}`)
  ;(event.target as HTMLInputElement).value = ''
}

function openExport() {
  if (store.cropChanged) return store.toast('请先确认或取消裁剪')
  store.exportOpen = true
}

function compareDown() {
  store.showOriginal = true
}
function compareUp() {
  store.showOriginal = false
}

async function logout() {
  const ok = await auth.logout()
  if (!ok) store.toast(auth.error || '退出失败，请重试')
}
</script>

<template>
  <header class="topbar">
    <div class="brand">
      <span class="brand-mark">
        <span class="brand-dot" />
      </span>
      <span class="brand-text">
        <span class="brand-name">PhotoLab</span>
        <span class="brand-sub">DSP PRACTICE</span>
      </span>
    </div>

    <span class="sep" />

    <div class="file">
      <span class="file-name">{{ store.image.name }}</span>
      <span class="file-meta">{{ store.image.width }} × {{ store.image.height }} · {{ megapixels }} MP</span>
    </div>

    <span class="spacer" />

    <div class="history">
      <button class="btn btn-ghost btn-icon" :disabled="!store.canUndo" title="撤销 (Ctrl+Z)" @click="store.undo()">
        <Icon name="undo" />
      </button>
      <button class="btn btn-ghost btn-icon" :disabled="!store.canRedo" title="重做 (Ctrl+Shift+Z)" @click="store.redo()">
        <Icon name="redo" />
      </button>
    </div>

    <button
      class="btn mode"
      :class="{ 'is-error': store.backend.status === 'error', 'is-off': !store.backend.enabled }"
      :title="store.backend.enabled ? '后端像素管线渲染，点击切换为前端模拟' : '点击连接后端渲染'"
      @click="store.toggleBackend()"
    >
      <span class="mode-dot" />
      {{ store.backendLabel }}
    </button>

    <button
      class="btn compare"
      title="按住查看原图"
      @pointerdown="compareDown"
      @pointerup="compareUp"
      @pointerleave="compareUp"
    >
      <Icon name="eye" :size="15" />
      对比
    </button>

    <span v-if="auth.user" class="user" :title="`当前用户：${auth.user.username}`">
      {{ auth.user.username }}
    </span>
    <button class="btn btn-ghost" :disabled="auth.submitting" title="退出登录" @click="logout">退出</button>

    <button class="btn" @click="pickFile">
      <Icon name="upload" :size="15" />
      上传
    </button>
    <input ref="fileInput" type="file" accept="image/*" class="hidden-input" @change="onFileChange" />

    <button class="btn btn-primary" @click="openExport">
      <Icon name="download" :size="15" />
      导出
    </button>
  </header>
</template>

<style scoped>
.topbar {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 58px;
  padding: 0 14px 0 16px;
  background: rgba(15, 18, 24, 0.86);
  border-bottom: 1px solid var(--line-soft);
  backdrop-filter: blur(14px);
  z-index: 5;
}
.brand {
  display: flex;
  align-items: center;
  gap: 9px;
}
.brand-mark {
  position: relative;
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: linear-gradient(135deg, #8b6dff, #4f8dff 60%, #22d3ee);
  box-shadow: 0 4px 14px rgba(124, 92, 255, 0.35);
}
.brand-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #fff;
}
.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.05;
}
.brand-name {
  font-size: 14.5px;
  font-weight: 650;
  letter-spacing: 0.01em;
}
.brand-sub {
  font-size: 8.5px;
  letter-spacing: 0.16em;
  color: var(--muted-2);
  margin-top: 2px;
}
.sep {
  width: 1px;
  height: 22px;
  background: var(--line);
  margin: 0 2px;
}
.file {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  min-width: 0;
}
.file-name {
  font-size: 12.5px;
  color: var(--text-2);
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.file-meta {
  font-size: 10.5px;
  color: var(--muted-2);
  font-variant-numeric: tabular-nums;
}
.history {
  display: flex;
  gap: 2px;
}
.compare {
  margin-left: 4px;
}
.user {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 150px;
  padding: 0 4px;
  font-size: 11.5px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user::before {
  content: '';
  flex: none;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent-2);
  box-shadow: 0 0 8px rgba(34, 211, 238, 0.5);
}
.mode {
  gap: 6px;
  padding: 0 10px;
  font-size: 11.5px;
  font-family: var(--mono);
  color: var(--muted);
}
.mode-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #40d684;
  box-shadow: 0 0 8px rgba(64, 214, 132, 0.6);
}
.mode.is-error {
  color: #f08a92;
  border-color: rgba(240, 97, 109, 0.35);
}
.mode.is-error .mode-dot {
  background: #f0616d;
  box-shadow: 0 0 8px rgba(240, 97, 109, 0.6);
}
.mode.is-off .mode-dot {
  background: #596276;
  box-shadow: none;
}
.hidden-input {
  display: none;
}
</style>
