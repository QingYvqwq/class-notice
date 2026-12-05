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
import type { ClassInfo, Notification } from '@/lib/types'

const props = defineProps<{
  notification: Notification
  classes: ClassInfo[]
  busy: boolean
  canEdit: boolean
  canPublish: boolean
  canRevoke: boolean
  activity: ActivityItem[]
  uploadProgress: string | null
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
        尚未收到该通知的实时事件。应用重启前的送达、展示、确认和转告状态需要通过服务端状态读取接口获取，当前 API 尚未提供该读取能力。
      </p>
    </section>
  </section>
</template>
