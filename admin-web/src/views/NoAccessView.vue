<script setup lang="ts">
import { useRouter } from 'vue-router'

import Button from '@/components/ui/button/Button.vue'
import { rolesSummary } from '@/lib/format'
import { useSessionStore } from '@/stores/session'

const router = useRouter()
const session = useSessionStore()

async function signOut(): Promise<void> {
  await session.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <main class="flex min-h-screen items-center justify-center bg-paper px-4 py-10">
    <div class="card w-full max-w-md p-6">
      <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">Class Notice 管理端</p>
      <h1 class="mt-2 text-xl font-semibold text-ink">没有管理权限</h1>
      <p class="mt-3 text-sm leading-6 text-muted">
        当前账号可以登录，但不具备系统管理员角色，无法使用管理端页面。教师请使用教师端应用，教室设备请使用教室端。
      </p>

      <dl class="mt-5 space-y-2 border-t border-line pt-4 text-sm">
        <div class="flex justify-between gap-3">
          <dt class="text-muted">账号</dt>
          <dd class="font-medium text-ink">{{ session.user?.display_name }}（{{ session.user?.username }}）</dd>
        </div>
        <div class="flex justify-between gap-3">
          <dt class="text-muted">角色</dt>
          <dd class="text-right text-ink">{{ rolesSummary(session.user?.roles ?? []) }}</dd>
        </div>
      </dl>

      <div class="mt-6">
        <Button class="w-full" type="button" @click="signOut">退出登录</Button>
      </div>
    </div>
  </main>
</template>
