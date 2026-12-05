<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

import PriorityTag from '@/components/PriorityTag.vue'
import {
  CATEGORY_LABEL,
  formatDateTime,
} from '@/lib/notification-logic'
import type { NotificationRevision } from '@/lib/types'

const props = defineProps<{
  title: string
  revisions: NotificationRevision[]
  loading: boolean
  error: string | null
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'retry'): void
}>()

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))
</script>

<template>
  <div class="overlay" role="dialog" aria-modal="true" aria-label="版本历史" @click.self="$emit('close')">
    <section class="dialog history-dialog">
      <header class="dialog-head">
        <div>
          <p class="eyebrow">版本历史</p>
          <h2>{{ title }}</h2>
          <p class="muted-text">每次修改保留完整内容；旧版本确认不会自动成为新版本确认。</p>
        </div>
        <button class="icon-button" type="button" aria-label="关闭" @click="$emit('close')">×</button>
      </header>

      <div v-if="loading" class="dialog-state" role="status">
        <span class="spinner" aria-hidden="true" />
        <p>正在加载版本…</p>
      </div>
      <div v-else-if="error" class="dialog-state error" role="alert">
        <p>{{ error }}</p>
        <button class="secondary-button compact" type="button" @click="$emit('retry')">重试</button>
      </div>
      <div v-else class="version-list">
        <article v-for="revision in revisions" :key="revision.id" class="version-card">
          <div class="version-card-head">
            <strong>版本 {{ revision.version }}</strong>
            <PriorityTag :priority="revision.priority" />
            <span class="category-chip">{{ CATEGORY_LABEL[revision.category] }}</span>
            <span class="version-time">{{ formatDateTime(revision.created_at) }}</span>
          </div>
          <h3>{{ revision.title }}</h3>
          <p class="version-body">{{ revision.body }}</p>
          <p v-if="revision.change_summary" class="version-summary">
            修改说明：{{ revision.change_summary }}
          </p>
          <p class="version-author">修改者 用户 #{{ revision.created_by }}</p>
        </article>
      </div>
    </section>
  </div>
</template>
