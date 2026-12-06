<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import Modal from '@/components/ui/modal/Modal.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { listAllClasses, listNotifications, revokeNotification } from '@/lib/api'
import {
  NOTIFICATION_CATEGORY_LABELS,
  NOTIFICATION_PRIORITY_LABELS,
  NOTIFICATION_STATUS_LABELS,
  errorMessage,
  formatBytes,
  formatDateTime,
} from '@/lib/format'
import type { Classroom, Notification, PageMeta } from '@/lib/types'

const items = ref<Notification[]>([])
const page = ref<PageMeta>({ next_cursor: null, has_more: false })
const classes = ref<Classroom[]>([])
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const notice = ref('')

const statusFilter = ref('')
const priorityFilter = ref('')
const classFilter = ref('')

const classNameById = computed(() => {
  const map = new Map<number, string>()
  for (const item of classes.value) map.set(item.id, item.name)
  return map
})

function statusTone(status: Notification['status']): 'ok' | 'warning' | 'error' | 'neutral' {
  if (status === 'delivered' || status === 'confirmed' || status === 'published') return 'ok'
  if (status === 'undeliverable') return 'error'
  if (status === 'draft') return 'warning'
  return 'neutral'
}

function priorityTone(priority: Notification['priority']): 'ok' | 'warning' | 'error' | 'neutral' {
  if (priority === 'urgent') return 'error'
  if (priority === 'important') return 'warning'
  return 'neutral'
}

async function load(reset = true): Promise<void> {
  if (reset) {
    loading.value = true
  } else {
    loadingMore.value = true
  }
  try {
    const result = await listNotifications({
      cursor: reset ? null : page.value.next_cursor,
      limit: 50,
      status: statusFilter.value,
      priority: priorityFilter.value,
      class_id: classFilter.value ? Number(classFilter.value) : null,
      include_revoked: true,
    })
    items.value = reset ? result.items : [...items.value, ...result.items]
    page.value = result.page
    error.value = ''
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

watch([statusFilter, priorityFilter, classFilter], () => {
  void load(true)
})

onMounted(async () => {
  const [, classResult] = await Promise.allSettled([load(true), listAllClasses()])
  if (classResult.status === 'fulfilled') {
    classes.value = classResult.value
  } else {
    error.value = [error.value, `班级：${errorMessage(classResult.reason)}`].filter(Boolean).join('；')
  }
})

const detail = ref<Notification | null>(null)

const revokeTarget = ref<Notification | null>(null)
const revokeReason = ref('')
const revokeBusy = ref(false)
const revokeError = ref('')

function openRevoke(notification: Notification): void {
  revokeTarget.value = notification
  revokeReason.value = ''
  revokeError.value = ''
}

async function confirmRevoke(): Promise<void> {
  if (!revokeTarget.value) return
  revokeBusy.value = true
  revokeError.value = ''
  try {
    const updated = await revokeNotification(revokeTarget.value.id, revokeReason.value.trim())
    const index = items.value.findIndex((item) => item.id === updated.id)
    if (index >= 0) items.value[index] = updated
    notice.value = `通知「${updated.title}」已撤销。`
    revokeTarget.value = null
  } catch (err) {
    revokeError.value = errorMessage(err)
  } finally {
    revokeBusy.value = false
  }
}
</script>

<template>
  <div class="space-y-5">
    <PageHeader title="通知" description="查看所有班级的通知状态与版本，并撤销需要下线的通知。发布与修改由教师端完成。">
      <template #actions>
        <Button variant="outline" type="button" :disabled="loading" @click="load(true)">
          {{ loading ? '刷新中…' : '刷新' }}
        </Button>
      </template>
    </PageHeader>

    <AlertBanner v-if="error" tone="error">{{ error }}</AlertBanner>
    <AlertBanner v-if="notice" tone="success">{{ notice }}</AlertBanner>

    <div class="flex flex-wrap items-end gap-3">
      <label class="block w-40">
        <span class="field-label">状态</span>
        <select v-model="statusFilter" class="field-input">
          <option value="">全部</option>
          <option v-for="(label, value) in NOTIFICATION_STATUS_LABELS" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
      <label class="block w-36">
        <span class="field-label">优先级</span>
        <select v-model="priorityFilter" class="field-input">
          <option value="">全部</option>
          <option v-for="(label, value) in NOTIFICATION_PRIORITY_LABELS" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
      <label class="block w-48">
        <span class="field-label">班级</span>
        <select v-model="classFilter" class="field-input">
          <option value="">全部班级</option>
          <option v-for="item in classes" :key="item.id" :value="String(item.id)">{{ item.name }}</option>
        </select>
      </label>
    </div>

    <div class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[920px] border-collapse">
          <thead class="bg-slate-50">
            <tr>
              <th class="th">通知</th>
              <th class="th">班级</th>
              <th class="th">状态</th>
              <th class="th">优先级 / 分类</th>
              <th class="th">版本</th>
              <th class="th">有效时间</th>
              <th class="th">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in items" :key="item.id" class="table-row">
              <td class="td max-w-[300px]">
                <p class="font-medium text-ink">{{ item.title }}</p>
                <p class="mt-0.5 line-clamp-2 text-xs leading-5 text-muted">{{ item.body }}</p>
              </td>
              <td class="td">{{ classNameById.get(item.class_id) ?? `班级 #${item.class_id}` }}</td>
              <td class="td">
                <StatusBadge :tone="statusTone(item.status)" :label="NOTIFICATION_STATUS_LABELS[item.status]" />
              </td>
              <td class="td">
                <div class="space-y-1">
                  <StatusBadge :tone="priorityTone(item.priority)" :label="NOTIFICATION_PRIORITY_LABELS[item.priority]" />
                  <p class="text-xs text-muted">{{ NOTIFICATION_CATEGORY_LABELS[item.category] }}</p>
                </div>
              </td>
              <td class="td text-muted">v{{ item.version }}</td>
              <td class="td whitespace-nowrap text-xs text-muted">
                <p>{{ formatDateTime(item.valid_from) }}</p>
                <p>至 {{ formatDateTime(item.valid_until) }}</p>
              </td>
              <td class="td">
                <div class="flex flex-wrap gap-1.5">
                  <Button variant="outline" size="sm" type="button" @click="detail = item">查看</Button>
                  <Button
                    v-if="item.status !== 'revoked'"
                    variant="danger-outline"
                    size="sm"
                    type="button"
                    @click="openRevoke(item)"
                  >
                    撤销
                  </Button>
                </div>
              </td>
            </tr>
            <tr v-if="loading">
              <td class="td py-10 text-center text-muted" colspan="7">正在加载通知…</td>
            </tr>
            <tr v-else-if="items.length === 0">
              <td class="td py-10 text-center text-muted" colspan="7">
                {{ statusFilter || priorityFilter || classFilter ? '没有匹配的通知。' : '暂无通知记录。' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="page.has_more" class="flex justify-center border-t border-line px-4 py-3">
        <Button variant="outline" size="sm" type="button" :disabled="loadingMore" @click="load(false)">
          {{ loadingMore ? '加载中…' : '加载更多' }}
        </Button>
      </div>
    </div>

    <Modal
      :open="detail !== null"
      :title="detail?.title ?? '通知详情'"
      width="lg"
      @close="detail = null"
    >
      <div v-if="detail" class="space-y-4">
        <div class="flex flex-wrap items-center gap-2">
          <StatusBadge :tone="statusTone(detail.status)" :label="NOTIFICATION_STATUS_LABELS[detail.status]" />
          <StatusBadge :tone="priorityTone(detail.priority)" :label="NOTIFICATION_PRIORITY_LABELS[detail.priority]" />
          <span class="text-xs text-muted">v{{ detail.version }}</span>
          <span class="text-xs text-muted">{{ NOTIFICATION_CATEGORY_LABELS[detail.category] }}</span>
        </div>

        <div class="whitespace-pre-wrap rounded-md border border-line bg-slate-50 px-3.5 py-3 text-sm leading-6 text-ink">
          {{ detail.body }}
        </div>

        <dl class="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt class="text-xs text-muted">班级</dt>
            <dd class="text-ink">{{ classNameById.get(detail.class_id) ?? `班级 #${detail.class_id}` }}</dd>
          </div>
          <div>
            <dt class="text-xs text-muted">创建时间</dt>
            <dd class="text-ink">{{ formatDateTime(detail.created_at) }}</dd>
          </div>
          <div>
            <dt class="text-xs text-muted">生效时间</dt>
            <dd class="text-ink">{{ formatDateTime(detail.valid_from) }}</dd>
          </div>
          <div>
            <dt class="text-xs text-muted">失效时间</dt>
            <dd class="text-ink">{{ formatDateTime(detail.valid_until) }}</dd>
          </div>
          <div>
            <dt class="text-xs text-muted">发布时间</dt>
            <dd class="text-ink">{{ formatDateTime(detail.published_at) }}</dd>
          </div>
          <div>
            <dt class="text-xs text-muted">撤销时间</dt>
            <dd class="text-ink">{{ formatDateTime(detail.revoked_at) }}</dd>
          </div>
        </dl>

        <div v-if="detail.attachments.length > 0">
          <p class="text-xs font-medium text-muted">附件</p>
          <ul class="mt-1.5 divide-y divide-line rounded-md border border-line">
            <li v-for="attachment in detail.attachments" :key="attachment.id" class="flex items-center justify-between gap-3 px-3 py-2 text-sm">
              <div class="min-w-0">
                <p class="truncate text-ink">{{ attachment.original_filename }}</p>
                <p class="text-xs text-muted">{{ attachment.content_type }} · {{ formatBytes(attachment.size_bytes) }}</p>
              </div>
              <span class="shrink-0 text-xs text-muted">{{ attachment.status }}</span>
            </li>
          </ul>
        </div>
      </div>
    </Modal>

    <Modal
      :open="revokeTarget !== null"
      title="撤销通知"
      description="撤销后教室端会停止展示该通知，操作会写入审计日志。撤销原因可选，最多 500 字。"
      width="sm"
      @close="revokeTarget = null"
    >
      <form v-if="revokeTarget" class="space-y-4" @submit.prevent="confirmRevoke">
        <div class="rounded-md border border-line bg-slate-50 px-3 py-2.5">
          <p class="text-sm font-medium text-ink">{{ revokeTarget.title }}</p>
          <p class="mt-0.5 text-xs text-muted">{{ classNameById.get(revokeTarget.class_id) ?? `班级 #${revokeTarget.class_id}` }}</p>
        </div>
        <label class="block">
          <span class="field-label">撤销原因（可选）</span>
          <textarea v-model="revokeReason" class="field-textarea" rows="3" maxlength="500" placeholder="例如：内容有误，已重新发布" />
        </label>

        <AlertBanner v-if="revokeError" tone="error">{{ revokeError }}</AlertBanner>

        <div class="flex justify-end gap-2 border-t border-line pt-4">
          <Button variant="outline" type="button" :disabled="revokeBusy" @click="revokeTarget = null">取消</Button>
          <Button variant="danger" type="submit" :disabled="revokeBusy">
            {{ revokeBusy ? '撤销中…' : '确认撤销' }}
          </Button>
        </div>
      </form>
    </Modal>
  </div>
</template>
