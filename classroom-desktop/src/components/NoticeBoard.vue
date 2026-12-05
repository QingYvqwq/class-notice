<script setup lang="ts">
import { computed } from 'vue'

import PriorityTag from '@/components/PriorityTag.vue'
import {
  CATEGORY_LABEL,
  formatDateTime,
  PRIORITY_LABEL,
} from '@/lib/notification-logic'
import type { Notification } from '@/lib/types'

const props = defineProps<{
  main: Notification | null
  secondary: Notification[]
  now: number
  syncing: boolean
  syncError: string | null
  hasCache: boolean
  mediaMessage: string | null
  online: boolean
}>()

defineEmits<{
  (event: 'retry'): void
  (event: 'openHistory'): void
  (event: 'openImages', notification: Notification): void
}>()

const imageCount = computed(() =>
  props.main
    ? props.main.attachments.filter(
        (item) => item.status === 'ready' && item.content_type.startsWith('image/'),
      ).length
    : 0,
)

const publishedText = computed(() =>
  props.main ? formatDateTime(props.main.published_at ?? props.main.created_at) : '',
)
const validUntilText = computed(() =>
  props.main ? formatDateTime(props.main.valid_until) : '',
)
const durationMinutes = computed(() =>
  props.main ? Math.max(1, Math.round(props.main.display_duration_seconds / 60)) : 0,
)

function secondaryNote(notification: Notification): string {
  if (notification.status === 'confirmed') {
    return '教师已确认'
  }
  if (notification.status === 'delivered') {
    return '已送达本设备'
  }
  return ''
}
</script>

<template>
  <div class="board">
    <section class="notice-main" :class="main ? `accent-${main.priority}` : 'empty'">
      <template v-if="main">
        <header class="notice-head">
          <div class="notice-tags">
            <PriorityTag :priority="main.priority" size="large" />
            <span class="category">{{ CATEGORY_LABEL[main.category] }}</span>
            <span class="version">版本 {{ main.version }}</span>
          </div>
          <p class="published">发布于 {{ publishedText }}</p>
        </header>

        <h2 class="notice-title" aria-live="polite">{{ main.title }}</h2>
        <div class="notice-body">{{ main.body }}</div>

        <footer class="notice-foot">
          <div class="notice-actions">
            <button
              v-if="imageCount > 0"
              class="primary-button compact"
              type="button"
              @click="$emit('openImages', main)"
            >
              查看图片（{{ imageCount }}）
            </button>
            <span v-if="mediaMessage" class="media-message" role="status">
              {{ mediaMessage }}
            </span>
          </div>
          <div class="notice-meta">
            <span>{{ PRIORITY_LABEL[main.priority] }}通知 · 展示约 {{ durationMinutes }} 分钟</span>
            <span>业务有效至 {{ validUntilText }}</span>
          </div>
          <p v-if="main.priority === 'urgent'" class="urgent-note">
            紧急通知需由教师确认或撤销后才会结束展示。
          </p>
        </footer>
      </template>

      <template v-else-if="syncing && !hasCache">
        <div class="state-block" role="status">
          <span class="spinner" aria-hidden="true" />
          <h2>正在同步本班通知</h2>
          <p>首次连接会读取当前通知与历史记录。</p>
        </div>
      </template>

      <template v-else-if="syncError && !hasCache">
        <div class="state-block error" role="alert">
          <h2>暂时无法获取通知</h2>
          <p>{{ syncError }}</p>
          <button class="primary-button compact" type="button" @click="$emit('retry')">
            重新同步
          </button>
        </div>
      </template>

      <template v-else>
        <div class="state-block">
          <p class="state-mark">当前</p>
          <h2>暂无需要立即展示的通知</h2>
          <p v-if="secondary.length > 0">右侧仍列出 {{ secondary.length }} 条当前有效通知。</p>
          <p v-else>新的班级通知到达后会显示在这里。</p>
          <p v-if="!online" class="state-hint">当前离线，继续展示本地缓存；恢复网络后自动同步。</p>
        </div>
      </template>
    </section>

    <aside class="notice-side">
      <header class="side-head">
        <div>
          <p class="eyebrow">本班</p>
          <h2>当前通知</h2>
        </div>
        <span class="count">{{ secondary.length }}</span>
      </header>

      <div v-if="secondary.length > 0" class="side-list">
        <article v-for="item in secondary" :key="`${item.id}-${item.version}`" class="side-item">
          <div class="side-item-head">
            <PriorityTag :priority="item.priority" />
            <span class="side-time">{{ formatDateTime(item.published_at ?? item.created_at) }}</span>
          </div>
          <h3>{{ item.title }}</h3>
          <p>{{ item.body }}</p>
          <span v-if="secondaryNote(item)" class="side-note">{{ secondaryNote(item) }}</span>
        </article>
      </div>
      <p v-else class="side-empty">暂无其他当前通知</p>

      <button class="secondary-button" type="button" @click="$emit('openHistory')">
        查看历史记录
      </button>
    </aside>
  </div>
</template>
