import { ref } from 'vue'
import { defineStore } from 'pinia'
import { api, setUnauthorizedHandler, type AuthUser } from '@/api/client'
import { useEditorStore } from '@/stores/editor'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<AuthUser | null>(null)
  const ready = ref(false)
  const submitting = ref(false)
  const error = ref('')

  setUnauthorizedHandler(() => {
    user.value = null
    useEditorStore().resetSession()
  })

  function messageOf(err: unknown): string {
    return err instanceof Error ? err.message : String(err)
  }

  async function init(): Promise<void> {
    try {
      user.value = await api.me()
    } catch {
      user.value = null
    } finally {
      ready.value = true
    }
  }

  async function login(username: string, password: string): Promise<boolean> {
    if (submitting.value) return false
    submitting.value = true
    error.value = ''
    try {
      user.value = await api.login(username, password)
      return true
    } catch (err) {
      error.value = messageOf(err)
      return false
    } finally {
      submitting.value = false
    }
  }

  async function register(username: string, password: string): Promise<boolean> {
    if (submitting.value) return false
    submitting.value = true
    error.value = ''
    try {
      user.value = await api.register(username, password)
      return true
    } catch (err) {
      error.value = messageOf(err)
      return false
    } finally {
      submitting.value = false
    }
  }

  async function logout(): Promise<boolean> {
    if (submitting.value) return false
    submitting.value = true
    error.value = ''
    try {
      await api.logout()
    } catch (err) {
      error.value = `退出失败：${messageOf(err)}`
      submitting.value = false
      return false
    }
    user.value = null
    useEditorStore().resetSession()
    submitting.value = false
    return true
  }

  return { user, ready, submitting, error, init, login, register, logout }
})
