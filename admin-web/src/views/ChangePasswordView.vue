<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import { errorMessage } from '@/lib/format'
import { useSessionStore } from '@/stores/session'

const router = useRouter()
const session = useSessionStore()

const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const error = ref('')
const submitting = ref(false)

async function submit(): Promise<void> {
  error.value = ''
  if (!currentPassword.value || !newPassword.value) {
    error.value = '请填写当前密码和新密码。'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    error.value = '两次输入的新密码不一致。'
    return
  }
  submitting.value = true
  try {
    await session.changePassword(currentPassword.value, newPassword.value)
    await router.replace('/')
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    submitting.value = false
  }
}

async function signOut(): Promise<void> {
  await session.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <main class="min-h-screen bg-paper px-4 py-10">
    <div class="mx-auto w-full max-w-md">
      <div class="mb-6 flex items-center justify-between">
        <div>
          <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">Class Notice 管理端</p>
          <h1 class="mt-2 text-xl font-semibold text-ink">修改密码</h1>
        </div>
        <Button variant="outline" size="sm" type="button" @click="signOut">退出登录</Button>
      </div>

      <div v-if="session.mustChangePassword" class="mb-4">
        <AlertBanner tone="warning" title="需要修改初始密码">
          当前账号使用管理员设置的初始密码，继续使用前必须设置新密码。
        </AlertBanner>
      </div>

      <form class="card space-y-4 p-5" @submit.prevent="submit">
        <label class="block">
          <span class="field-label">当前密码</span>
          <input v-model="currentPassword" class="field-input" type="password" autocomplete="current-password" :disabled="submitting" />
        </label>
        <label class="block">
          <span class="field-label">新密码</span>
          <input v-model="newPassword" class="field-input" type="password" autocomplete="new-password" :disabled="submitting" />
        </label>
        <label class="block">
          <span class="field-label">确认新密码</span>
          <input v-model="confirmPassword" class="field-input" type="password" autocomplete="new-password" :disabled="submitting" />
        </label>

        <AlertBanner v-if="error" tone="error">{{ error }}</AlertBanner>

        <div class="flex items-center justify-between gap-3 pt-1">
          <p class="text-xs leading-5 text-muted">修改成功后，除当前会话外的其他会话会被撤销。</p>
          <Button type="submit" :disabled="submitting">{{ submitting ? '保存中…' : '保存新密码' }}</Button>
        </div>
      </form>

      <p class="mt-4 text-center text-xs text-muted">
        登录账号：{{ session.user?.display_name }}（{{ session.user?.username }}）
      </p>
    </div>
  </main>
</template>
