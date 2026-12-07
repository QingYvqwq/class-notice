<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import ConfirmDialog from '@/components/ui/confirm-dialog/ConfirmDialog.vue'
import Modal from '@/components/ui/modal/Modal.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { listAllClasses, listDevices, rePairDevice, revokeDevice } from '@/lib/api'
import { DEVICE_STATUS_LABELS, errorMessage, formatDateTime } from '@/lib/format'
import type { Classroom, Device, DeviceEnrollmentSession, PageMeta } from '@/lib/types'

const items = ref<Device[]>([])
const page = ref<PageMeta>({ next_cursor: null, has_more: false })
const classes = ref<Classroom[]>([])
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const notice = ref('')

const classNameById = computed(() => {
  const map = new Map<number, string>()
  for (const item of classes.value) map.set(item.id, item.name)
  return map
})

function statusTone(status: Device['status']): 'ok' | 'warning' | 'neutral' {
  if (status === 'active') return 'ok'
  if (status === 'unbound') return 'warning'
  return 'neutral'
}

async function load(reset = true): Promise<void> {
  if (reset) {
    loading.value = true
  } else {
    loadingMore.value = true
  }
  try {
    const result = await listDevices({
      cursor: reset ? null : page.value.next_cursor,
      limit: 50,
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

onMounted(async () => {
  const [, classResult] = await Promise.allSettled([load(true), listAllClasses()])
  if (classResult.status === 'fulfilled') {
    classes.value = classResult.value
  } else {
    error.value = [error.value, `班级：${errorMessage(classResult.reason)}`].filter(Boolean).join('；')
  }
})

// ---- Revoke ----
const revokeTarget = ref<Device | null>(null)
const revokeBusy = ref(false)

async function confirmRevoke(): Promise<void> {
  if (!revokeTarget.value) return
  revokeBusy.value = true
  try {
    const updated = await revokeDevice(revokeTarget.value.id)
    const index = items.value.findIndex((item) => item.id === updated.id)
    if (index >= 0) items.value[index] = updated
    notice.value = `设备已撤销：${updated.label ?? updated.public_id}。`
    revokeTarget.value = null
  } catch (err) {
    error.value = errorMessage(err)
    revokeTarget.value = null
  } finally {
    revokeBusy.value = false
  }
}

// ---- Re-pair ----
const rePairTarget = ref<Device | null>(null)
const rePairResult = ref<DeviceEnrollmentSession | null>(null)
const rePairBusy = ref(false)
const rePairError = ref('')
const copyState = ref<{ payload: boolean; secret: boolean }>({ payload: false, secret: false })
const copyError = ref('')

function openRePair(device: Device): void {
  rePairTarget.value = device
  rePairResult.value = null
  rePairError.value = ''
  copyState.value = { payload: false, secret: false }
  copyError.value = ''
}

async function startRePair(): Promise<void> {
  if (!rePairTarget.value) return
  rePairBusy.value = true
  rePairError.value = ''
  try {
    rePairResult.value = await rePairDevice(rePairTarget.value.id)
    await load(true)
  } catch (err) {
    rePairError.value = errorMessage(err)
  } finally {
    rePairBusy.value = false
  }
}

async function copyText(text: string, field: 'payload' | 'secret'): Promise<void> {
  copyError.value = ''
  try {
    await navigator.clipboard.writeText(text)
    copyState.value = { ...copyState.value, [field]: true }
  } catch {
    copyState.value = { ...copyState.value, [field]: false }
    copyError.value = '浏览器拒绝了剪贴板访问，请手动选择文本复制。'
  }
}
</script>

<template>
  <div class="space-y-5">
    <PageHeader title="教室设备" description="查看已登记设备、撤销访问或生成重新配对会话。重新配对会返回一次性配对载荷与密钥。">
      <template #actions>
        <Button variant="outline" type="button" :disabled="loading" @click="load(true)">
          {{ loading ? '刷新中…' : '刷新' }}
        </Button>
      </template>
    </PageHeader>

    <AlertBanner v-if="error" tone="error">{{ error }}</AlertBanner>
    <AlertBanner v-if="notice" tone="success">{{ notice }}</AlertBanner>

    <div class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[820px] border-collapse">
          <thead class="bg-slate-50">
            <tr>
              <th class="th">设备</th>
              <th class="th">绑定班级</th>
              <th class="th">状态</th>
              <th class="th">应用版本</th>
              <th class="th">最后在线</th>
              <th class="th">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="device in items" :key="device.id" class="table-row">
              <td class="td">
                <p class="font-medium text-ink">{{ device.label ?? `设备 #${device.id}` }}</p>
                <p class="mt-0.5 break-all font-mono text-xs text-muted">{{ device.public_id }}</p>
              </td>
              <td class="td">
                <span v-if="device.class_id != null" class="text-sm text-ink">
                  {{ classNameById.get(device.class_id) ?? `班级 #${device.class_id}` }}
                </span>
                <span v-else class="text-sm text-muted">未绑定班级</span>
              </td>
              <td class="td">
                <div class="space-y-1">
                  <StatusBadge :tone="statusTone(device.status)" :label="DEVICE_STATUS_LABELS[device.status]" />
                  <StatusBadge
                    v-if="device.status === 'active'"
                    :tone="device.is_online ? 'ok' : 'neutral'"
                    :label="device.is_online ? '在线' : '离线'"
                  />
                </div>
              </td>
              <td class="td text-muted">{{ device.app_version ?? '—' }}</td>
              <td class="td whitespace-nowrap text-muted">{{ formatDateTime(device.last_seen_at) }}</td>
              <td class="td">
                <div class="flex flex-wrap gap-1.5">
                  <Button variant="outline" size="sm" type="button" @click="openRePair(device)">
                    重新配对
                  </Button>
                  <Button
                    v-if="device.status !== 'revoked'"
                    variant="danger-outline"
                    size="sm"
                    type="button"
                    @click="revokeTarget = device"
                  >
                    撤销
                  </Button>
                </div>
              </td>
            </tr>
            <tr v-if="loading">
              <td class="td py-10 text-center text-muted" colspan="6">正在加载设备…</td>
            </tr>
            <tr v-else-if="items.length === 0">
              <td class="td py-10 text-center text-muted" colspan="6">
                尚未登记教室设备。设备首次启动后会在教室端生成配对码，由班主任在教师端完成绑定。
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
      :open="rePairTarget !== null"
      :title="rePairTarget ? `重新配对：${rePairTarget.label ?? rePairTarget.public_id}` : '重新配对'"
      description="生成一次性配对会话。教室端使用配对载荷与密钥完成绑定，过期后需重新生成。"
      width="md"
      @close="rePairTarget = null"
    >
      <div class="space-y-4">
        <AlertBanner v-if="rePairError" tone="error">{{ rePairError }}</AlertBanner>
        <AlertBanner v-if="copyError" tone="warning">{{ copyError }}</AlertBanner>

        <template v-if="rePairResult">
          <AlertBanner tone="warning" title="配对密钥包含访问凭证">
            仅通过受控渠道交给对应教室设备，不要张贴或发送到群聊。
          </AlertBanner>

          <div>
            <p class="text-xs text-muted">配对载荷（qr_payload）</p>
            <textarea class="field-textarea mt-1 font-mono text-xs" rows="3" readonly :value="rePairResult.qr_payload" />
            <div class="mt-1.5 flex items-center justify-between">
              <span v-if="copyState.payload" class="text-xs text-emerald-700">已复制</span>
              <span v-else class="text-xs text-muted">也可用教室端扫码读取</span>
              <button class="text-xs text-accent hover:underline" type="button" @click="copyText(rePairResult.qr_payload, 'payload')">
                复制载荷
              </button>
            </div>
          </div>

          <div>
            <p class="text-xs text-muted">配对密钥（enrollment_secret）</p>
            <textarea class="field-textarea mt-1 font-mono text-xs" rows="2" readonly :value="rePairResult.enrollment_secret" />
            <div class="mt-1.5 flex items-center justify-between">
              <span v-if="copyState.secret" class="text-xs text-emerald-700">已复制</span>
              <span v-else class="text-xs text-muted">丢失后需重新生成配对会话</span>
              <button class="text-xs text-accent hover:underline" type="button" @click="copyText(rePairResult.enrollment_secret, 'secret')">
                复制密钥
              </button>
            </div>
          </div>

          <dl class="grid gap-2 border-t border-line pt-3 text-sm sm:grid-cols-2">
            <div>
              <dt class="text-xs text-muted">配对会话 ID</dt>
              <dd class="break-all font-mono text-xs text-ink">{{ rePairResult.enrollment_id }}</dd>
            </div>
            <div>
              <dt class="text-xs text-muted">过期时间</dt>
              <dd class="text-ink">{{ formatDateTime(rePairResult.expires_at) }}</dd>
            </div>
          </dl>
        </template>

        <div class="flex justify-end gap-2 border-t border-line pt-4">
          <Button variant="outline" type="button" :disabled="rePairBusy" @click="rePairTarget = null">关闭</Button>
          <Button type="button" :disabled="rePairBusy" @click="startRePair">
            {{ rePairBusy ? '生成中…' : rePairResult ? '重新生成' : '生成配对会话' }}
          </Button>
        </div>
      </div>
    </Modal>

    <ConfirmDialog
      :open="revokeTarget !== null"
      title="撤销设备"
      message="撤销后该设备的凭证立即失效，教室端将无法同步或展示通知，必须重新配对后才能使用。"
      confirm-label="撤销设备"
      :busy="revokeBusy"
      @cancel="revokeTarget = null"
      @confirm="confirmRevoke"
    />
  </div>
</template>
