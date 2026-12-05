<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import PriorityTag from '@/components/PriorityTag.vue'
import {
  activityLabel,
  CATEGORY_LABEL,
  formatBytes,
  formatDateTime,
  STATUS_LABEL,
} from '@/lib/notification-logic'
import type { ActivityItem } from '@/composables/useTeacher'
import type {
  ClassInfo,
  Notification,
  NotificationStatusEvent,
  NotificationStatusSummary,
  NotificationVersionStatus,
} from '@/lib/types'

const props = defineProps<{
  notification: Notification
  classes: ClassInfo[]
  busy: boolean
  canEdit: boolean
  canPublish: boolean
  canRevoke: boolean
  activity: ActivityItem[]
  uploadProgress: string | null
  statusSummary: NotificationStatusSummary | null
  statusLoading: boolean
  statusError: string | null
}>()

const emit = defineEmits<{
  (event: 'edit'): void
  (event: 'publish', publishAtLocal: string | null): void
  (event: 'revoke', reason: string | null): void
  (event: 'acknowledge'): void
  (event: 'forward', note: string | null): void
  (event: 'upload', files: File[]): void
  (event: 'viewImages'): void
  (event: 'history'): void
}>()

const scheduledAt = ref('')
const revokeOpen = ref(false)
const revokeReason = ref('')
const forwardOpen = ref(false)
const forwardNote = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

watch(
  () => [props.notification.id, props.notification.version],
  () => {
    scheduledAt.value = ''
    revokeOpen.value = false
    revokeReason.value = ''
    forwardOpen.value = false
    forwardNote.value = ''
  },
)

const className = computed(
  () =>
    props.classes.find((item) => item.id === props.notification.class_id)?.name ??
    `班级 #${props.notification.class_id}`,
)
const imageCount = computed(
  () =>
    props.notification.attachments.filter(
      (item) => item.status === 'ready' && item.content_type.startsWith('image/'),
    ).length,
)
const canAcknowledge = computed(
  () =>
    props.notification.status === 'published' ||
    props.notification.status === 'delivered',
)
const canForward = computed(() => props.notification.status === 'confirmed')
const isRevoked = computed(() => props.notification.status === 'revoked')
const isDraft = computed(() => props.notification.status === 'draft')
const statusVersions = computed(() => props.statusSummary?.versions ?? [])
const statusTimeline = computed(() => [...(props.statusSummary?.timeline ?? [])].reverse())

const STATUS_EVENT_LABEL: Record<NotificationStatusEvent['kind'], string> = {
  delivered: '设备已送达',
  displayed: '教室已展示',
  acknowledged: '教师首次确认',
  forwarded: '教师转告',
}

function deliveryText(status: NotificationVersionStatus): string {
  if (status.delivered_count === 0) {
    return '尚未送达'
  }
  const first = status.first_delivered_at ? formatDateTime(status.first_delivered_at) : ''
  return `${status.delivered_count} 次${first ? ` · 首次 ${first}` : ''}`
}

function displayedText(status: NotificationVersionStatus): string {
  if (status.displayed_count === 0) {
    return '尚未展示'
  }
  const first = status.first_displayed_at ? formatDateTime(status.first_displayed_at) : ''
  return `${status.displayed_count} 次${first ? ` · 首次 ${first}` : ''}`
}

function acknowledgeText(status: NotificationVersionStatus): string {
  if (!status.acknowledged_by_name || !status.acknowledged_at) {
    return '尚未确认'
  }
  return `${status.acknowledged_by_name} · ${formatDateTime(status.acknowledged_at)}`
}

function forwardText(status: NotificationVersionStatus): string {
  if (status.forwarded_count === 0) {
    return '尚未转告'
  }
  const name = status.forwarded_by_name ?? `用户 #${status.forwarded_by ?? '?'}`
  const time = status.last_forwarded_at ? formatDateTime(status.last_forwarded_at) : ''
  const suffix = status.forwarded_count > 1 ? ` · 共 ${status.forwarded_count} 次` : ''
  return `${name}${time ? ` · ${time}` : ''}${suffix}`
}

function timelineActor(event: NotificationStatusEvent): string {
  return event.actor_name ?? event.device_name ?? '—'
}

function chooseFiles(): void {
  fileInput.value?.click()
}

function handleFiles(event: Event): void {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  input.value = ''
  if (files.length > 0) {
    emit('upload', files)
  }
}

function submitRevoke(): void {
  emit('revoke', revokeReason.value.trim() || null)
}

function submitForward(): void {
  forwardOpen.value = false
  emit('forward', forwardNote.value.trim() || null)
}
</script>

<template>
  <section class="work-panel detail-panel">
    <header class="work-head">
      <div class="detail-title-block">
        <div class="detail-tags">
          <PriorityTag :priority="notification.priority" />
          <span class="status-chip" :class="`status-${notification.status}`">
            {{ STATUS_LABEL[notification.status] }}
          </span>
          <span class="category-chip">{{ CATEGORY_LABEL[notification.category] }}</span>
          <span class="version-chip">版本 {{ notification.version }}</span>
        </div>
        <h2 class="detail-title">{{ notification.title }}</h2>
      </div>
      <div class="detail-actions">
        <button v-if="canEdit" class="secondary-button compact" type="button" :disabled="busy" @click="$emit('edit')">
          编辑
        </button>
        <button class="text-button" type="button" @click="$emit('history')">版本历史</button>
      </div>
    </header>

    <div class="detail-body">{{ notification.body }}</div>

    <dl class="detail-meta">
      <div>
        <dt>班级</dt>
        <dd>{{ className }}</dd>
      </div>
      <div>
        <dt>创建时间</dt>
        <dd>{{ formatDateTime(notification.created_at) }}</dd>
      </div>
      <div>
        <dt>最近更新</dt>
        <dd>{{ formatDateTime(notification.updated_at) }}</dd>
      </div>
      <div>
        <dt>发布时间</dt>
        <dd>{{ notification.published_at ? formatDateTime(notification.published_at) : '尚未发布' }}</dd>
      </div>
      <div v-if="notification.scheduled_for">
        <dt>定时发布</dt>
        <dd>{{ formatDateTime(notification.scheduled_for) }}</dd>
      </div>
      <div>
        <dt>业务有效期至</dt>
        <dd>{{ formatDateTime(notification.valid_until) }}</dd>
      </div>
      <div>
        <dt>展示时长</dt>
        <dd>{{ Math.max(1, Math.round(notification.display_duration_seconds / 60)) }} 分钟</dd>
      </div>
      <div>
        <dt>创建者</dt>
        <dd>用户 #{{ notification.created_by }}</dd>
      </div>
    </dl>

    <section class="detail-section">
      <div class="section-head">
        <h3>图片附件</h3>
        <button
          v-if="imageCount > 0"
          class="secondary-button compact"
          type="button"
          @click="$emit('viewImages')"
        >
          查看图片（{{ imageCount }}）
        </button>
      </div>
      <ul v-if="notification.attachments.length > 0" class="attachment-list">
        <li v-for="attachment in notification.attachments" :key="attachment.id">
          <span class="attachment-name">{{ attachment.original_filename }}</span>
          <span class="attachment-meta">
            {{ formatBytes(attachment.size_bytes) }}
            <template v-if="attachment.width && attachment.height">
              · {{ attachment.width }}×{{ attachment.height }}
            </template>
            · 版本 {{ attachment.notification_version }}
          </span>
        </li>
      </ul>
      <p v-else class="muted-text">当前版本没有图片附件。</p>

      <div v-if="canEdit && !isRevoked" class="upload-block">
        <input
          ref="fileInput"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          multiple
          hidden
          @change="handleFiles"
        />
        <button class="secondary-button compact" type="button" :disabled="busy" @click="chooseFiles">
          上传图片
        </button>
        <span class="upload-hint">最多 9 张，单张 ≤50 MB，总量 ≤100 MB；服务端会验证实际内容。</span>
        <p v-if="uploadProgress" class="upload-progress" role="status">{{ uploadProgress }}</p>
      </div>
    </section>

    <section v-if="isDraft" class="detail-section publish-section">
      <h3>{{ notification.status === 'draft' ? '发布' : '发布状态' }}</h3>
      <p v-if="notification.scheduled_for" class="muted-text">
        已设置为草稿，将于 {{ formatDateTime(notification.scheduled_for) }} 自动发布。
      </p>
      <div v-if="canPublish" class="publish-row">
        <button class="primary-button" type="button" :disabled="busy" @click="$emit('publish', null)">
          立即发布
        </button>
        <input v-model="scheduledAt" type="datetime-local" :disabled="busy" />
        <button
          class="secondary-button"
          type="button"
          :disabled="busy || !scheduledAt"
          @click="$emit('publish', scheduledAt)"
        >
          定时发布
        </button>
      </div>
      <p v-else class="muted-text">只有创建者可以发布该草稿。</p>
    </section>

    <section class="detail-section">
      <h3>确认与转告</h3>
      <div class="action-row">
        <button
          v-if="canAcknowledge"
          class="primary-button"
          type="button"
          :disabled="busy"
          @click="$emit('acknowledge')"
        >
          确认通知
        </button>
        <button
          v-if="canForward"
          class="secondary-button"
          type="button"
          :disabled="busy"
          @click="forwardOpen = !forwardOpen"
        >
          转告
        </button>
        <span class="muted-text">
          {{ canForward ? '只有该版本首次确认者可以转告。' : '确认后由该版本首次确认者转告。' }}
        </span>
      </div>
      <div v-if="forwardOpen" class="inline-confirm">
        <label class="field">
          <span>转告备注（可选）</span>
          <input v-model="forwardNote" type="text" maxlength="500" :disabled="busy" />
        </label>
        <div class="inline-confirm-actions">
          <button class="primary-button compact" type="button" :disabled="busy" @click="submitForward">
            确认转告
          </button>
          <button class="secondary-button compact" type="button" @click="forwardOpen = false">取消</button>
        </div>
      </div>
    </section>

    <section class="detail-section">
      <div class="section-head">
        <h3>送达与确认状态</h3>
        <span class="muted-text">
          {{ statusLoading ? '正在读取…' : '服务端记录 · 按通知版本' }}
        </span>
      </div>

      <p v-if="statusError" class="form-error" role="alert">{{ statusError }}</p>
      <p v-else-if="statusLoading && !statusSummary" class="muted-text">正在读取状态记录…</p>
      <template v-else-if="statusSummary">
        <div v-for="version in statusVersions" :key="version.version" class="status-version">
          <header class="status-version-head">
            <strong>版本 {{ version.version }}</strong>
            <span v-if="version.version === notification.version" class="status-current">
              当前版本
            </span>
            <span class="muted-text">{{ formatDateTime(version.revision_created_at) }} 创建</span>
          </header>
          <dl class="status-grid">
            <div>
              <dt>送达</dt>
              <dd>{{ deliveryText(version) }}</dd>
            </div>
            <div>
              <dt>展示</dt>
              <dd>{{ displayedText(version) }}</dd>
            </div>
            <div>
              <dt>首次确认</dt>
              <dd>{{ acknowledgeText(version) }}</dd>
            </div>
            <div>
              <dt>转告</dt>
              <dd>{{ forwardText(version) }}</dd>
            </div>
          </dl>
        </div>

        <h4 class="status-timeline-title">状态时间线</h4>
        <ol v-if="statusTimeline.length > 0" class="status-timeline">
          <li v-for="(event, index) in statusTimeline" :key="`${event.kind}-${event.notification_version}-${index}`">
            <span class="status-event-kind">{{ STATUS_EVENT_LABEL[event.kind] }}</span>
            <span class="version-chip">版本 {{ event.notification_version }}</span>
            <span class="status-event-actor">{{ timelineActor(event) }}</span>
            <span class="status-event-time">{{ formatDateTime(event.occurred_at) }}</span>
          </li>
        </ol>
        <p v-else class="muted-text">该通知尚未产生送达、展示、确认或转告记录。</p>
      </template>
    </section>

    <section v-if="canRevoke && !isRevoked" class="detail-section danger-section">
      <h3>撤销通知</h3>
      <p class="muted-text">撤销后教室端停止展示，历史与确认记录保留。</p>
      <button
        v-if="!revokeOpen"
        class="danger-button"
        type="button"
        :disabled="busy"
        @click="revokeOpen = true"
      >
        撤销通知
      </button>
      <div v-else class="inline-confirm">
        <label class="field">
          <span>撤销原因（可选）</span>
          <input v-model="revokeReason" type="text" maxlength="500" :disabled="busy" />
        </label>
        <div class="inline-confirm-actions">
          <button class="danger-button" type="button" :disabled="busy" @click="submitRevoke">
            确认撤销
          </button>
          <button class="secondary-button" type="button" @click="revokeOpen = false">取消</button>
        </div>
      </div>
    </section>

    <section class="detail-section">
      <div class="section-head">
        <h3>实时事件</h3>
        <span class="muted-text">仅显示本次运行收到的事件</span>
      </div>
      <ol v-if="activity.length > 0" class="activity-list">
        <li v-for="item in activity" :key="item.eventId">
          <span>{{ activityLabel(item.type) }}</span>
          <span v-if="item.version">版本 {{ item.version }}</span>
          <span>{{ formatDateTime(item.occurredAt) }}</span>
        </li>
      </ol>
      <p v-else class="muted-text">
        本次运行尚未收到该通知的实时事件；完整状态见上方服务端记录。
      </p>
    </section>
  </section>
</template>
