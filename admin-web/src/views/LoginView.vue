<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { getReadiness } from '@/lib/api'
import { errorMessage } from '@/lib/format'
import { useSessionStore } from '@/stores/session'

type ConnectionState = 'checking' | 'ready' | 'unavailable'

const router = useRouter()
const route = useRoute()
const session = useSessionStore()

const connection = ref<ConnectionState>('checking')
const connectionMessage = ref('正在检查服务端连接')
const username = ref('')
const password = ref('')
const formMessage = ref('')
const submitting = ref(false)

onMounted(async () => {
  try {
    const health = await getReadiness()
    connection.value = health.status === 'ok' ? 'ready' : 'unavailable'
    connectionMessage.value = health.status === 'ok' ? '服务端可用' : '服务端降级，请稍后重试'
  } catch (error) {
    connection.value = 'unavailable'
    connectionMessage.value = errorMessage(error)
  }
})

function redirectTarget(): string {
  const value = route.query.redirect
  if (typeof value === 'string' && value.startsWith('/') && !value.startsWith('//')) {
    return value
  }
  return '/'
}

async function submit(): Promise<void> {
  formMessage.value = ''
  if (!username.value.trim() || !password.value) {
    formMessage.value = '请输入用户名和密码。'
    return
  }
  submitting.value = true
  try {
    await session.login(username.value.trim(), password.value)
    if (session.mustChangePassword) {
      await router.replace({ name: 'change-password' })
    } else {
      await router.replace(redirectTarget())
    }
  } catch (error) {
    formMessage.value = errorMessage(error)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="grid min-h-screen bg-paper lg:grid-cols-[minmax(0,1fr)_480px]">
    <section class="hidden border-r border-line bg-white px-12 py-14 lg:flex lg:flex-col lg:justify-between">
      <div>
        <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">Class Notice</p>
        <h1 class="mt-6 max-w-lg text-4xl font-semibold leading-tight text-ink">
          让班级通知可靠地到达教室。
        </h1>
        <p class="mt-5 max-w-md text-sm leading-6 text-muted">
          管理端用于维护教师账号与授权范围、班级班主任、教室设备，并查看通知与审计记录。教师端负责发布，教室端负责展示。
        </p>
      </div>
      <dl class="grid max-w-md grid-cols-2 gap-6 border-t border-line pt-6 text-sm">
        <div>
          <dt class="text-muted">登录方式</dt>
          <dd class="mt-1 font-medium text-ink">服务端 Cookie 会话</dd>
        </div>
        <div>
          <dt class="text-muted">权限</dt>
          <dd class="mt-1 font-medium text-ink">仅系统管理员</dd>
        </div>
      </dl>
    </section>

    <section class="flex items-center justify-center px-5 py-10 sm:px-10">
      <div class="w-full max-w-sm">
        <div class="mb-8">
          <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">管理端</p>
          <h2 class="mt-3 text-2xl font-semibold text-ink">系统管理员登录</h2>
          <p class="mt-2 text-sm leading-6 text-muted">
            使用服务器初始化的管理员账号登录。首次登录后必须修改初始密码。
          </p>
        </div>

        <div class="mb-6 flex items-center justify-between rounded-md border border-line bg-white px-3 py-2.5">
          <span class="text-sm text-muted">服务端</span>
          <StatusBadge
            :tone="connection === 'ready' ? 'ok' : connection === 'checking' ? 'neutral' : 'warning'"
            :label="connection === 'ready' ? '可用' : connection === 'checking' ? '检查中' : '不可用'"
          />
        </div>

        <form class="space-y-4" @submit.prevent="submit">
          <label class="block">
            <span class="field-label">用户名</span>
            <input
              v-model="username"
              class="field-input"
              autocomplete="username"
              placeholder="管理员用户名"
              type="text"
              :disabled="submitting"
            />
          </label>
          <label class="block">
            <span class="field-label">密码</span>
            <input
              v-model="password"
              class="field-input"
              autocomplete="current-password"
              placeholder="密码"
              type="password"
              :disabled="submitting"
            />
          </label>

          <Button class="w-full" type="submit" :disabled="submitting">
            {{ submitting ? '登录中…' : '登录' }}
          </Button>
        </form>

        <div v-if="formMessage" class="mt-4">
          <AlertBanner tone="error">{{ formMessage }}</AlertBanner>
        </div>

        <p v-if="connection === 'unavailable'" class="mt-4 text-sm text-red-700">{{ connectionMessage }}</p>
        <p class="mt-2 text-xs leading-5 text-muted">
          试点入口使用自签名 IP 证书，浏览器显示证书警告属于预期现象。
        </p>
      </div>
    </section>
  </main>
</template>
