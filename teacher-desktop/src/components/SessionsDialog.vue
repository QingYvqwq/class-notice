<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

import { formatDateTime, formatRelative } from '@/lib/notification-logic'
import type { SessionInfo } from '@/lib/types'

const props = defineProps<{
  sessions: SessionInfo[]
  loading: boolean
  error: string | null
  now: number
  displayName: string
  username: string
  storageLabel: string
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'retry'): void
  (event: 'revoke', sessionId: number): void
  (event: 'openPassword'): void
}>()

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))

function clientLabel(session: SessionInfo): string {
  return session.client_type === 'desktop_teacher' ? 'Windows 教师端' : '管理 WebUI'
}
</script>

<template>
  <div class="overlay" role="dialog" aria-modal="true" aria-label="账号与会话" @click.self="$emit('close')">
    <section class="dialog account-dialog">
      <header class="dialog-head">
        <div>
          <p class="eyebrow">账号</p>
          <h2>{{ displayName }}</h2>
          <p class="muted-text">@{{ username }} · 会话存储：{{ storageLabel }}</p>
        </div>
        <button class="icon-button" type="button" aria-label="关闭" @click="$emit('close')">×</button>
      </header>

      <div class="dialog-section">
        <div class="section-head">
          <h3>当前有效会话</h3>
          <button class="secondary-button compact" type="button" @click="$emit('openPassword')">
            修改密码
          </button>
        </div>
        <div v-if="loading" class="dialog-state" role="status">
          <span class="spinner" aria-hidden="true" />
          <p>正在加载会话…</p>
        </div>
        <div v-else-if="error" class="dialog-state error" role="alert">
          <p>{{ error }}</p>
          <button class="secondary-button compact" type="button" @click="$emit('retry')">重试</button>
        </div>
        <ul v-else class="session-list">
          <li v-for="session in sessions" :key="session.id" class="session-item">
            <div>
              <strong>{{ clientLabel(session) }}</strong>
              <span v-if="session.current" class="current-badge">当前会话</span>
              <p>
                创建于 {{ formatDateTime(session.created_at) }}
                · 最近活动 {{ formatRelative(session.last_seen_at, now) }}
              </p>
              <p v-if="session.expires_at">到期时间 {{ formatDateTime(session.expires_at) }}</p>
              <p v-else>桌面端会话不自动到期，可由管理员撤销</p>
            </div>
            <button
              v-if="!session.current"
              class="secondary-button compact"
              type="button"
              @click="$emit('revoke', session.id)"
            >
              撤销
            </button>
          </li>
        </ul>
      </div>

      <p class="dialog-note">
        修改密码会撤销其他设备上的旧会话。Windows token 自动轮换策略仍为 PENDING（P05）。
      </p>
    </section>
  </div>
</template>
