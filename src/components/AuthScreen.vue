<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const mode = ref<'login' | 'register'>('login')
const username = ref('')
const password = ref('')

const submitLabel = computed(() => {
  if (auth.submitting) return mode.value === 'login' ? '登录中…' : '注册中…'
  return mode.value === 'login' ? '登录' : '注册并登录'
})

function switchMode(next: 'login' | 'register') {
  if (auth.submitting) return
  mode.value = next
  auth.error = ''
}

async function submit() {
  const name = username.value.trim()
  if (!name || !password.value) {
    auth.error = '请输入用户名和密码'
    return
  }
  if (mode.value === 'login') {
    await auth.login(name, password.value)
  } else {
    await auth.register(name, password.value)
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-glow" aria-hidden="true" />
    <div class="auth-card">
      <div class="brand">
        <span class="brand-mark">
          <span class="brand-dot" />
        </span>
        <span class="brand-text">
          <span class="brand-name">PhotoLab</span>
          <span class="brand-sub">数字信号与图像处理实践</span>
        </span>
      </div>

      <div class="tabs" role="tablist" aria-label="登录或注册">
        <button
          type="button"
          class="tab"
          :class="{ 'is-active': mode === 'login' }"
          role="tab"
          :aria-selected="mode === 'login'"
          :disabled="auth.submitting"
          @click="switchMode('login')"
        >
          登录
        </button>
        <button
          type="button"
          class="tab"
          :class="{ 'is-active': mode === 'register' }"
          role="tab"
          :aria-selected="mode === 'register'"
          :disabled="auth.submitting"
          @click="switchMode('register')"
        >
          注册
        </button>
      </div>

      <form class="form" @submit.prevent="submit">
        <label class="field">
          <span>用户名</span>
          <input
            v-model="username"
            type="text"
            name="username"
            autocomplete="username"
            placeholder="3-32 位字母、数字或下划线"
            maxlength="32"
            autofocus
            :disabled="auth.submitting"
          />
        </label>
        <label class="field">
          <span>密码</span>
          <input
            v-model="password"
            type="password"
            name="password"
            :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
            placeholder="8-128 位字符"
            maxlength="128"
            :disabled="auth.submitting"
          />
        </label>
        <p v-if="mode === 'register'" class="hint">用户名不区分大小写；密码至少 8 位。</p>
        <p v-if="auth.error" class="error" role="alert">{{ auth.error }}</p>
        <button class="submit" type="submit" :disabled="auth.submitting">{{ submitLabel }}</button>
      </form>
      <p class="foot">登录后即可上传、调色并导出图片</p>
    </div>
  </div>
</template>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: 24px;
  overflow: hidden;
  background:
    radial-gradient(circle at 18% 0%, rgba(124, 92, 255, 0.2), transparent 45%),
    radial-gradient(circle at 85% 100%, rgba(34, 211, 238, 0.1), transparent 45%),
    var(--bg);
}
.auth-glow {
  position: absolute;
  width: 560px;
  height: 560px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(124, 92, 255, 0.2), transparent 65%);
  filter: blur(20px);
  pointer-events: none;
}
.auth-card {
  position: relative;
  width: min(400px, 100%);
  padding: 28px;
  border-radius: 18px;
  background: var(--panel);
  border: 1px solid var(--line);
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.55);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}
.brand-mark {
  position: relative;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #8b6dff, #4f8dff 60%, #22d3ee);
  box-shadow: 0 4px 14px rgba(124, 92, 255, 0.35);
}
.brand-dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #fff;
}
.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
}
.brand-name {
  font-size: 17px;
  font-weight: 650;
  letter-spacing: 0.01em;
}
.brand-sub {
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--muted-2);
}
.tabs {
  display: flex;
  gap: 6px;
  margin: 24px 0 18px;
  padding: 4px;
  border-radius: 10px;
  background: var(--bg-2);
  border: 1px solid var(--line-soft);
}
.tab {
  flex: 1;
  height: 32px;
  border-radius: 7px;
  color: var(--muted);
  font-size: 12.5px;
  transition: background 0.15s, color 0.15s;
}
.tab.is-active {
  background: var(--accent-soft);
  color: var(--text);
}
.tab:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  color: var(--muted);
}
.field input {
  height: 38px;
  padding: 0 12px;
  border-radius: 9px;
  background: var(--bg-2);
  border: 1px solid var(--line);
  color: var(--text);
  font-size: 13px;
  outline: none;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.field input:focus {
  border-color: var(--accent-line);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.field input::placeholder {
  color: var(--muted-2);
}
.field input:disabled {
  opacity: 0.6;
}
.hint {
  margin: -4px 0 0;
  font-size: 11px;
  color: var(--muted-2);
  line-height: 1.6;
}
.error {
  margin: 0;
  padding: 8px 10px;
  border-radius: 8px;
  background: rgba(240, 97, 109, 0.1);
  border: 1px solid rgba(240, 97, 109, 0.3);
  color: #f08a92;
  font-size: 12px;
  line-height: 1.5;
}
.submit {
  height: 38px;
  margin-top: 2px;
  border-radius: 9px;
  background: linear-gradient(135deg, #7c5cff, #4f8dff);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  box-shadow: 0 6px 18px rgba(124, 92, 255, 0.32);
  transition: filter 0.15s, transform 0.15s;
}
.submit:hover:not(:disabled) {
  filter: brightness(1.08);
}
.submit:active:not(:disabled) {
  transform: translateY(1px);
}
.submit:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.foot {
  margin: 16px 0 0;
  text-align: center;
  font-size: 11px;
  color: var(--muted-2);
}
</style>