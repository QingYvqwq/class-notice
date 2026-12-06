<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import Button from '@/components/ui/button/Button.vue'
import { rolesSummary } from '@/lib/format'
import { useSessionStore } from '@/stores/session'

const route = useRoute()
const router = useRouter()
const session = useSessionStore()

const menuOpen = ref(false)
const signingOut = ref(false)

const navItems = [
  { name: 'overview', label: '总览', path: '/' },
  { name: 'teachers', label: '教师账号', path: '/teachers' },
  { name: 'classes', label: '班级', path: '/classes' },
  { name: 'devices', label: '设备', path: '/devices' },
  { name: 'notifications', label: '通知', path: '/notifications' },
  { name: 'audit', label: '审计日志', path: '/audit' },
]

const title = computed(() => (route.meta.title as string | undefined) ?? '管理端')
const roleText = computed(() => rolesSummary(session.user?.roles ?? []))

async function signOut(): Promise<void> {
  signingOut.value = true
  await session.logout()
  signingOut.value = false
  await router.push({ name: 'login' })
}
</script>

<template>
  <div class="min-h-screen bg-paper">
    <aside class="fixed inset-y-0 left-0 hidden w-56 flex-col border-r border-line bg-white lg:flex">
      <div class="border-b border-line px-5 py-5">
        <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">Class Notice</p>
        <p class="mt-1 text-base font-semibold text-ink">管理端</p>
      </div>
      <nav class="flex-1 space-y-0.5 px-3 py-4">
        <RouterLink
          v-for="item in navItems"
          :key="item.name"
          :to="item.path"
          class="block rounded-md px-3 py-2 text-sm font-medium transition-colors"
          :class="
            route.name === item.name
              ? 'bg-slate-100 text-ink'
              : 'text-muted hover:bg-slate-50 hover:text-ink'
          "
        >
          {{ item.label }}
        </RouterLink>
      </nav>
      <div class="border-t border-line px-5 py-4">
        <p class="text-xs leading-5 text-muted">试点环境 · 自签名证书</p>
        <p class="mt-1 text-xs leading-5 text-muted">接口与页面同源，会话由服务端 Cookie 管理。</p>
      </div>
    </aside>

    <div class="lg:pl-56">
      <header class="sticky top-0 z-30 border-b border-line bg-white">
        <div class="flex items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div class="flex min-w-0 items-center gap-3">
            <button
              type="button"
              class="rounded-md border border-line px-2.5 py-1.5 text-sm text-ink hover:bg-slate-50 lg:hidden"
              aria-label="切换导航"
              @click="menuOpen = !menuOpen"
            >
              菜单
            </button>
            <div class="min-w-0">
              <p class="truncate text-sm font-semibold text-ink">{{ title }}</p>
              <p class="truncate text-xs text-muted">{{ roleText }}</p>
            </div>
          </div>
          <div class="flex items-center gap-3">
            <div class="hidden text-right sm:block">
              <p class="text-sm font-medium text-ink">{{ session.user?.display_name }}</p>
              <p class="text-xs text-muted">{{ session.user?.username }}</p>
            </div>
            <Button variant="outline" size="sm" type="button" :disabled="signingOut" @click="signOut">
              {{ signingOut ? '退出中…' : '退出' }}
            </Button>
          </div>
        </div>

        <nav v-if="menuOpen" class="border-t border-line px-4 py-2 lg:hidden">
          <RouterLink
            v-for="item in navItems"
            :key="item.name"
            :to="item.path"
            class="block rounded-md px-2 py-2 text-sm font-medium"
            :class="route.name === item.name ? 'bg-slate-100 text-ink' : 'text-muted'"
            @click="menuOpen = false"
          >
            {{ item.label }}
          </RouterLink>
        </nav>
      </header>

      <main class="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:py-8">
        <RouterView />
      </main>
    </div>
  </div>
</template>
