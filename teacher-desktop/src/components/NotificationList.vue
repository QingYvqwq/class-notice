<script setup lang="ts">
import { computed } from 'vue'

import PriorityTag from '@/components/PriorityTag.vue'
import { formatDateTime, STATUS_LABEL } from '@/lib/notification-logic'
import type { ClassInfo, Notification } from '@/lib/types'

const props = defineProps<{
  notifications: Notification[]
  classes: ClassInfo[]
  loading: boolean
  error: string | null
  selectedId: number | null
  statusFilter: string
  priorityFilter: string
  canCreate: boolean
}>()

const emit = defineEmits<{
  (event: 'select', notificationId: number): void
  (event: 'new'): void
  (event: 'update:status', value: string): void
  (event: 'update:priority', value: string): void
  (event: 'retry'): void
}>()

const classNames = computed(() => new Map(props.classes.map((item) => [item.id, item.name])))

function className(classId: number): string {
  return classNames.value.get(classId) ?? `班级 #${classId}`
}

function displayTime(notification: Notification): string {
  if (notification.status === 'draft' && notification.scheduled_for) {
    return `定时 ${formatDateTime(notification.scheduled_for)}`
  }
  return formatDateTime(notification.published_at ?? notification.created_at)
}

function cardSummary(notification: Notification): string {
  if (notification.status === 'draft' && notification.scheduled_for) {
    return '已设置定时发布'
  }
  if (notification.status === 'revoked') {
    return `已撤销 · 版本 ${notification.version}`
  }
  return `${STATUS_LABEL[notification.status]} · 版本 ${notification.version}`
}
</script>

<template>
  <aside class="notice-rail">
    <header class="rail-head">
      <div>
        <p class="eyebrow">通知</p>
        <h2>通知列表</h2>
      </div>
      <button class="primary-button compact" type="button" :disabled="!canCreate" @click="$emit('new')">
        新建通知
      </button>
    </header>

    <div class="rail-filters">
      <label class="field inline">
        <span>状态</span>
        <select
          :value="statusFilter"
          @change="$emit('update:status', ($event.target as HTMLSelectElement).value)"
        >
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="published">已发布</option>
          <option value="delivered">已送达</option>
          <option value="confirmed">已确认</option>
          <option value="undeliverable">无法送达</option>
          <option value="revoked">已撤销</option>
        </select>
      </label>
      <label class="field inline">
        <span>优先级</span>
        <select
          :value="priorityFilter"
          @change="$emit('update:priority', ($event.target as HTMLSelectElement).value)"
        >
          <option value="">全部优先级</option>
          <option value="urgent">紧急</option>
          <option value="important">重要</option>
          <option value="normal">普通</option>
        </select>
      </label>
    </div>

    <div class="rail-meta">
      <span>已加载 {{ notifications.length }} 条</span>
      <span>按创建时间倒序</span>
    </div>

    <div v-if="loading && notifications.length === 0" class="rail-state" role="status">
      <span class="spinner" aria-hidden="true" />
      <p>正在加载通知…</p>
    </div>
    <div v-else-if="error && notifications.length === 0" class="rail-state error" role="alert">
      <p>{{ error }}</p>
      <button class="secondary-button compact" type="button" @click="$emit('retry')">重试</button>
    </div>
    <div v-else-if="notifications.length === 0" class="rail-state">
      <p>当前筛选条件下没有通知。</p>
      <p class="muted-text" v-if="canCreate">点击“新建通知”开始撰写。</p>
      <p class="muted-text" v-else>当前账号没有被分配可管理的班级，请联系管理员。</p>
    </div>

    <div v-else class="rail-list">
      <button
        v-for="item in notifications"
        :key="item.id"
        type="button"
        class="notice-card"
        :class="{ selected: item.id === selectedId }"
        @click="$emit('select', item.id)"
      >
        <div class="notice-card-top">
          <PriorityTag :priority="item.priority" />
          <span class="notice-status" :class="`status-${item.status}`">
            {{ STATUS_LABEL[item.status] }}
          </span>
          <span class="notice-time">{{ displayTime(item) }}</span>
        </div>
        <h3>{{ item.title }}</h3>
        <p>{{ item.body }}</p>
        <div class="notice-card-foot">
          <span>{{ className(item.class_id) }}</span>
          <span>{{ cardSummary(item) }}</span>
        </div>
      </button>
    </div>

    <p v-if="error && notifications.length > 0" class="rail-inline-error" role="alert">
      {{ error }}
    </p>
  </aside>
</template>
