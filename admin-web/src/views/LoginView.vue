<script setup lang="ts">
import { onMounted, ref } from 'vue'

import Button from '@/components/ui/button/Button.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { getReadiness } from '@/lib/api'

type ConnectionState = 'checking' | 'ready' | 'unavailable'

const connection = ref<ConnectionState>('checking')
const connectionMessage = ref('正在检查服务端连接')
const formMessage = ref('')

onMounted(async () => {
  try {
    const health = await getReadiness()
    connection.value = health.status === 'ok' ? 'ready' : 'unavailable'
    connectionMessage.value = health.status === 'ok' ? '服务端可用' : '服务端降级'
  } catch (error) {
    connection.value = 'unavailable'
    connectionMessage.value = error instanceof Error ? error.message : '无法连接服务端'
  }
})

function showPhaseNotice() {
  formMessage.value = '登录与权限功能将在阶段 2 接入；当前骨架不模拟登录成功。'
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
          管理端用于维护教师账号、班级授权和设备。教师端负责发布，教室端负责展示；服务端负责权限、版本和审计。
        </p>
      </div>
      <dl class="grid max-w-md grid-cols-2 gap-6 border-t border-line pt-6 text-sm">
        <div>
          <dt class="text-muted">当前阶段</dt>
          <dd class="mt-1 font-medium text-ink">工程基础</dd>
        </div>
        <div>
          <dt class="text-muted">认证状态</dt>
          <dd class="mt-1 font-medium text-ink">待阶段 2 接入</dd>
        </div>
      </dl>
    </section>

    <section class="flex items-center justify-center px-5 py-10 sm:px-10">
      <div class="w-full max-w-sm">
        <div class="mb-8">
          <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">管理端</p>
          <h2 class="mt-3 text-2xl font-semibold text-ink">登录</h2>
          <p class="mt-2 text-sm leading-6 text-muted">
            使用管理员账号进入管理界面。当前工程骨架不提供模拟登录。
          </p>
        </div>

        <div class="mb-6 flex items-center justify-between rounded-md border border-line bg-white px-3 py-2.5">
          <span class="text-sm text-muted">服务端</span>
          <StatusBadge
            :tone="connection === 'ready' ? 'ok' : connection === 'checking' ? 'neutral' : 'warning'"
            :label="connection === 'ready' ? '可用' : connection === 'checking' ? '检查中' : '不可用'"
          />
        </div>

        <form class="space-y-4" @submit.prevent="showPhaseNotice">
          <label class="block">
            <span class="mb-1.5 block text-sm font-medium text-ink">用户名</span>
            <input
              class="h-10 w-full rounded-md border border-line bg-white px-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/15"
              autocomplete="username"
              placeholder="管理员用户名"
              type="text"
            />
          </label>
          <label class="block">
            <span class="mb-1.5 block text-sm font-medium text-ink">密码</span>
            <input
              class="h-10 w-full rounded-md border border-line bg-white px-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/15"
              autocomplete="current-password"
              placeholder="密码"
              type="password"
            />
          </label>

          <Button class="w-full" type="submit">登录</Button>
        </form>

        <p v-if="formMessage" class="mt-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm leading-5 text-amber-900">
          {{ formMessage }}
        </p>
        <p class="mt-3 text-sm text-muted">{{ connectionMessage }}</p>
      </div>
    </section>
  </main>
</template>
