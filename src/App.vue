<script setup lang="ts">
import { onMounted } from 'vue'
import AuthScreen from '@/components/AuthScreen.vue'
import EditorShell from '@/components/EditorShell.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

onMounted(() => {
  void auth.init()
})
</script>

<template>
  <div v-if="!auth.ready" class="auth-loading">
    <span class="loading-dot" />
    正在检查登录状态…
  </div>
  <AuthScreen v-else-if="!auth.user" />
  <EditorShell v-else />
</template>

<style scoped>
.auth-loading {
  height: 100dvh;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--muted);
  font-size: 13px;
  background: var(--bg);
}
.loading-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent-2);
  box-shadow: 0 0 10px rgba(34, 211, 238, 0.6);
  animation: pulse 1.1s ease-in-out infinite;
}
@keyframes pulse {
  0%,
  100% {
    opacity: 0.35;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1.1);
  }
}
</style>