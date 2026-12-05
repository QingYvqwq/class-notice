<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

import PriorityTag from '@/components/PriorityTag.vue'
import {
  CATEGORY_LABEL,
  formatDateTime,
  STATUS_LABEL,
} from '@/lib/notification-logic'
import type { Notification } from '@/lib/types'

defineProps<{
  items: Notification[]
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'openImages', notification: Notification): void
}>()

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})

function imageCount(notification: Notification): number {
  return notification.attachments.filter(
    (item) => item.status === 'ready' && item.content_type.startsWith('image/'),
  ).length
}
</script>

<template>
  <div class="overlay history-overlay" role="dialog" aria-modal="true" aria-label="历史通知" @click.self="$emit('close')">
    <section class="history-panel">
      <header class="overlay-head">
        <div>
          <p class="eyebrow">本班历史</p>
          <h2>通知历史</h2>
          <p class="overlay-note">历史永久保留；已撤销通知不再作为当前通知展示。</p>
        </div>
        <button class="icon-button" type="button" aria-label="关闭历史记录" @click="$emit('close')">
          ×
        </button>
      </header>

      <div v-if="items.length > 0" class="history-list">
        <article v-for="item in items" :key="item.id" class="history-item">
          <div class="history-item-head">
            <PriorityTag :priority="item.priority" />
            <span class="history-category">{{ CATEGORY_LABEL[item.category] }}</span>
            <span class="history-status" :class="`status-${item.status}`">
              {{ STATUS_LABEL[item.status] }}
            </span>
            <span class="history-time">
              {{ formatDateTime(item.published_at ?? item.created_at) }}
            </span>
          </div>
          <h3>{{ item.title }}</h3>
          <p>{{ item.body }}</p>
          <div class="history-item-foot">
            <span>版本 {{ item.version }}</span>
            <button
              v-if="imageCount(item) > 0"
              class="text-button"
              type="button"
              @click="$emit('openImages', item)"
            >
              查看图片（{{ imageCount(item) }}）
            </button>
          </div>
        </article>
      </div>
      <p v-else class="history-empty">本地尚无历史通知。</p>
    </section>
  </div>
</template>
