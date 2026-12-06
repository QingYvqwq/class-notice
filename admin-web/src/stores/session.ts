import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import * as api from '@/lib/api'
import { isSystemAdmin as checkSystemAdmin } from '@/lib/format'
import type { CurrentUser } from '@/lib/types'

export const useSessionStore = defineStore('session', () => {
  const user = ref<CurrentUser | null>(null)
  const initialized = ref(false)
  const loading = ref(false)

  const isAuthenticated = computed(() => user.value !== null)
  const isSystemAdmin = computed(() => checkSystemAdmin(user.value))
  const mustChangePassword = computed(() => user.value?.must_change_password === true)

  function clear(): void {
    user.value = null
    api.clearCsrfFallback()
  }

  async function bootstrap(force = false): Promise<void> {
    if (initialized.value && !force) return
    loading.value = true
    try {
      user.value = await api.getCurrentUser()
    } catch {
      user.value = null
    } finally {
      initialized.value = true
      loading.value = false
    }
  }

  async function login(username: string, password: string): Promise<CurrentUser> {
    loading.value = true
    try {
      const response = await api.login(username, password)
      user.value = response.user
      initialized.value = true
      return response.user
    } finally {
      loading.value = false
    }
  }

  async function logout(): Promise<void> {
    loading.value = true
    try {
      await api.logout()
    } catch {
      // A revoked or expired session still needs local cleanup.
    } finally {
      clear()
      initialized.value = true
      loading.value = false
    }
  }

  async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await api.changePassword(currentPassword, newPassword)
    if (user.value) {
      user.value = { ...user.value, must_change_password: false }
    }
  }

  function handleUnauthorized(): void {
    clear()
    initialized.value = true
  }

  return {
    user,
    initialized,
    loading,
    isAuthenticated,
    isSystemAdmin,
    mustChangePassword,
    bootstrap,
    login,
    logout,
    changePassword,
    handleUnauthorized,
  }
})
