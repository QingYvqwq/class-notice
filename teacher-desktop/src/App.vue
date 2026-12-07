<script setup lang="ts">
import { computed, ref } from 'vue'

import BindDeviceDialog from '@/components/BindDeviceDialog.vue'
import ChangePasswordScreen from '@/components/ChangePasswordScreen.vue'
import DeviceGrantDialog from '@/components/DeviceGrantDialog.vue'
import HistoryDialog from '@/components/HistoryDialog.vue'
import ImageViewer from '@/components/ImageViewer.vue'
import LoginScreen from '@/components/LoginScreen.vue'
import NotificationDetail from '@/components/NotificationDetail.vue'
import NotificationEditor from '@/components/NotificationEditor.vue'
import NotificationList from '@/components/NotificationList.vue'
import PasswordChangeDialog from '@/components/PasswordChangeDialog.vue'
import SessionsDialog from '@/components/SessionsDialog.vue'
import { useTeacher } from '@/composables/useTeacher'
import type { NotificationCreateInput, NotificationUpdateInput } from '@/lib/api'
import { ROLE_LABEL } from '@/lib/notification-logic'
import type { NotificationPriority, NotificationStatus } from '@/lib/types'

const {
  phase,
  user,
  authBusy,
  authError,
  passwordError,
  serverUrl,
  packagedServerUrl,
  serverSettingsOpen,
  serverTestBusy,
  serverMessage,
  serverMessageKind,
  storageLabel,
  classes,
  devices,
  deviceError,
  selectedClassId,
  activeClass,
  activeDevice,
  notifications,
  listLoading,
  listError,
  statusFilter,
  priorityFilter,
  selected,
  selectedId,
  detailLoading,
  detailError,
  revisions,
  revisionsLoading,
  revisionsError,
  statusSummary,
  statusLoading,
  statusError,
  busy,
  toast,
  now,
  sessions,
  sessionsLoading,
  sessionsError,
  wsConnected,
  selectedActivity,
  uploadProgress,
  grantDialogOpen,
  grantBusy,
  grantError,
  bindDialogOpen,
  bindBusy,
  bindError,
  viewerOpen,
  viewerImages,
  viewerIndex,
  viewerTitle,
  viewerLoading,
  viewerError,
  viewerCanPrev,
  viewerCanNext,
  canEditSelected,
  canPublishSelected,
  canRevokeSelected,
  login,
  logout,
  changePassword,
  setClassFilter,
  setStatusFilter,
  setPriorityFilter,
  loadNotifications,
  selectNotification,
  refreshSelected,
  createNotification,
  updateNotification,
  publishNotification,
  revokeNotification,
  acknowledgeNotification,
  forwardNotification,
  uploadFiles,
  loadRevisions,
  loadSessions,
  openGrantDialog,
  closeGrantDialog,
  grantDeviceAccess,
  openBindDialog,
  closeBindDialog,
  bindClassroomDevice,
  revokeSession,
  openViewer,
  closeViewer,
  previousImage,
  nextImage,
  clearToast,
  clearPasswordError,
  toggleServerSettings,
  testServerUrl,
  saveServerUrl,
  resetServerUrl,
} = useTeacher()

const editorMode = ref<'none' | 'create' | 'edit'>('none')
const sessionsOpen = ref(false)
const historyOpen = ref(false)
const passwordDialogOpen = ref(false)

const roleText = computed(() => {
  if (!user.value || user.value.roles.length === 0) {
    return '未分配角色'
  }
  const labels = user.value.roles.map((item) => ROLE_LABEL[item.role_code] ?? item.role_code)
  return labels.length > 2
    ? `${labels.slice(0, 2).join(' · ')} +${labels.length - 2}`
    : labels.join(' · ')
})
const canCreate = computed(() => classes.value.length > 0)
const classroomStatus = computed(() => {
  if (deviceError.value) {
    return { label: '设备状态不可用', tone: 'warn' as const }
  }
  if (selectedClassId.value == null) {
    const bound = devices.value.filter((item) => item.status === 'active')
    if (bound.length === 0) {
      return { label: '教室未绑定', tone: 'warn' as const }
    }
    const online = bound.filter((item) => item.is_online).length
    return {
      label: `教室在线 ${online}/${bound.length}`,
      tone: online > 0 ? ('ok' as const) : ('warn' as const),
    }
  }
  if (!activeDevice.value) {
    return { label: '教室未绑定', tone: 'warn' as const }
  }
  return activeDevice.value.is_online
    ? { label: '教室在线', tone: 'ok' as const }
    : { label: '教室离线', tone: 'warn' as const }
})
const defaultClassId = computed(() => selectedClassId.value ?? classes.value[0]?.id ?? null)
const classFilterValue = computed(() =>
  selectedClassId.value == null ? '' : String(selectedClassId.value),
)

function onClassChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value
  setClassFilter(value ? Number(value) : null)
}

function confirmDiscardEditor(): boolean {
  if (editorMode.value === 'none') {
    return true
  }
  return window.confirm('当前编辑内容尚未保存，确定放弃吗？')
}

function handleSelect(notificationId: number): void {
  if (!confirmDiscardEditor()) {
    return
  }
  editorMode.value = 'none'
  void selectNotification(notificationId)
}

function handleNew(): void {
  if (!confirmDiscardEditor()) {
    return
  }
  editorMode.value = 'create'
}

function handleEdit(): void {
  if (!selected.value) {
    return
  }
  editorMode.value = 'edit'
}

async function handleCreate(payload: NotificationCreateInput): Promise<void> {
  const created = await createNotification(payload)
  if (created) {
    editorMode.value = 'none'
  }
}

async function handleUpdate(payload: NotificationUpdateInput): Promise<void> {
  const updated = await updateNotification(payload)
  if (updated) {
    editorMode.value = 'none'
  }
}

async function handleLogin(username: string, password: string): Promise<void> {
  await login(username, password)
}

async function handleLogout(): Promise<void> {
  sessionsOpen.value = false
  historyOpen.value = false
  passwordDialogOpen.value = false
  await logout()
}

async function handleChangePassword(currentPassword: string, newPassword: string): Promise<void> {
  await changePassword(currentPassword, newPassword)
}

async function handlePasswordDialogSubmit(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  const ok = await changePassword(currentPassword, newPassword)
  if (ok) {
    passwordDialogOpen.value = false
    clearPasswordError()
    void loadSessions()
  }
}

function openSessions(): void {
  sessionsOpen.value = true
  void loadSessions()
}

function openHistory(): void {
  if (!selected.value) {
    return
  }
  historyOpen.value = true
  void loadRevisions()
}

function openPasswordDialog(): void {
  clearPasswordError()
  passwordDialogOpen.value = true
}

function handlePublish(publishAtLocal: string | null): void {
  void publishNotification(publishAtLocal)
}

function handleRevoke(reason: string | null): void {
  void revokeNotification(reason)
}

function handleAcknowledge(): void {
  void acknowledgeNotification()
}

function handleForward(note: string | null): void {
  void forwardNotification(note)
}

function handleUpload(files: File[]): void {
  void uploadFiles(files)
}

function handleViewImages(): void {
  if (selected.value) {
    void openViewer(selected.value)
  }
}

function setStatus(value: string): void {
  setStatusFilter(value as '' | NotificationStatus)
}

function setPriority(value: string): void {
  setPriorityFilter(value as '' | NotificationPriority)
}
</script>

<template>
  <div v-if="phase === 'boot'" class="boot-screen">
    <span class="spinner" aria-hidden="true" />
    <h1>正在恢复教师会话</h1>
    <p>检查本地安全存储与服务端状态…</p>
  </div>

  <LoginScreen
    v-else-if="phase === 'login'"
    :busy="authBusy"
    :error="authError"
    :storage-label="storageLabel"
    :server-url="serverUrl"
    :default-server-url="packagedServerUrl"
    :server-settings-open="serverSettingsOpen"
    :server-test-busy="serverTestBusy"
    :server-message="serverMessage"
    :server-message-kind="serverMessageKind"
    @login="handleLogin"
    @toggle-server-settings="toggleServerSettings"
    @test-server="testServerUrl"
    @save-server="saveServerUrl"
    @reset-server="resetServerUrl"
  />

  <ChangePasswordScreen
    v-else-if="phase === 'change-password'"
    :busy="authBusy"
    :error="passwordError"
    :display-name="user?.display_name ?? ''"
    @submit="handleChangePassword"
    @cancel="handleLogout"
  />

  <div v-else class="app-shell">
    <header class="app-bar">
      <div class="brand">
        <p class="eyebrow">Class Notice</p>
        <h1>班级信息教师端</h1>
      </div>

      <div class="bar-center">
        <label class="class-picker">
          <span>班级范围</span>
          <select :value="classFilterValue" @change="onClassChange">
            <option value="">全部班级</option>
            <option v-for="item in classes" :key="item.id" :value="String(item.id)">
              {{ item.name }}
            </option>
          </select>
        </label>
        <span class="connection-pill" :class="classroomStatus.tone" :title="deviceError ?? ''">
          <span class="dot" aria-hidden="true" />
          {{ classroomStatus.label }}
        </span>
        <span class="connection-pill" :class="wsConnected ? 'ok' : 'warn'">
          <span class="dot" aria-hidden="true" />
          {{ wsConnected ? '实时已连接' : '实时重连中' }}
        </span>
      </div>

      <div class="bar-user">
        <button class="secondary-button compact" type="button" @click="openBindDialog">
          绑定设备
        </button>
        <button class="secondary-button compact" type="button" @click="openGrantDialog">
          教师授权
        </button>
        <button class="user-button" type="button" @click="openSessions">
          <strong>{{ user?.display_name }}</strong>
          <span>{{ roleText }}</span>
        </button>
        <button class="text-button" type="button" :disabled="authBusy" @click="handleLogout">
          退出
        </button>
      </div>
    </header>

    <main class="workspace">
      <NotificationList
        :notifications="notifications"
        :classes="classes"
        :loading="listLoading"
        :error="listError"
        :selected-id="selectedId"
        :status-filter="statusFilter"
        :priority-filter="priorityFilter"
        :can-create="canCreate"
        @select="handleSelect"
        @new="handleNew"
        @update:status="setStatus"
        @update:priority="setPriority"
        @retry="loadNotifications"
      />

      <div class="work-area">
        <div v-if="detailLoading && selected" class="inline-loading" role="status">
          正在刷新通知详情…
        </div>

        <NotificationEditor
          v-if="editorMode !== 'none'"
          :mode="editorMode"
          :notification="selected"
          :classes="classes"
          :default-class-id="defaultClassId"
          :busy="busy"
          @create="handleCreate"
          @update="handleUpdate"
          @cancel="editorMode = 'none'"
        />

        <template v-else-if="selected">
          <div v-if="detailError" class="work-error" role="alert">
            <p>{{ detailError }}</p>
            <button class="secondary-button compact" type="button" @click="refreshSelected">
              重试
            </button>
          </div>
          <NotificationDetail
            v-else
            :notification="selected"
            :classes="classes"
            :busy="busy"
            :can-edit="canEditSelected"
            :can-publish="canPublishSelected"
            :can-revoke="canRevokeSelected"
            :activity="selectedActivity"
            :upload-progress="uploadProgress"
            :status-summary="statusSummary"
            :status-loading="statusLoading"
            :status-error="statusError"
            @edit="handleEdit"
            @publish="handlePublish"
            @revoke="handleRevoke"
            @acknowledge="handleAcknowledge"
            @forward="handleForward"
            @upload="handleUpload"
            @view-images="handleViewImages"
            @history="openHistory"
          />
        </template>

        <div v-else class="empty-work">
          <p class="eyebrow">工作区</p>
          <h2>{{ canCreate ? '选择或新建一条通知' : '当前账号没有可用班级' }}</h2>
          <p v-if="canCreate">
            从左侧选择通知查看详情，或新建通知起草并发布。
            {{ activeClass ? `当前筛选：${activeClass.name}` : '' }}
          </p>
          <p v-else>
            教师账号的班级范围由管理员分配。请联系管理员分配班主任、任课教师范围或设备授权。
          </p>
          <button v-if="canCreate" class="primary-button" type="button" @click="handleNew">
            新建通知
          </button>
        </div>
      </div>
    </main>

    <div v-if="toast" class="toast" :class="`toast-${toast.kind}`" role="status">
      <span>{{ toast.text }}</span>
      <button class="toast-close" type="button" aria-label="关闭提示" @click="clearToast">×</button>
    </div>

    <HistoryDialog
      v-if="historyOpen && selected"
      :title="selected.title"
      :revisions="revisions"
      :loading="revisionsLoading"
      :error="revisionsError"
      @close="historyOpen = false"
      @retry="loadRevisions"
    />

    <BindDeviceDialog
      v-if="bindDialogOpen"
      :classes="classes"
      :busy="bindBusy"
      :error="bindError"
      @close="closeBindDialog"
      @submit="bindClassroomDevice"
    />

    <DeviceGrantDialog
      v-if="grantDialogOpen"
      :busy="grantBusy"
      :error="grantError"
      @close="closeGrantDialog"
      @submit="grantDeviceAccess"
    />

    <SessionsDialog
      v-if="sessionsOpen"
      :sessions="sessions"
      :loading="sessionsLoading"
      :error="sessionsError"
      :now="now"
      :display-name="user?.display_name ?? ''"
      :username="user?.username ?? ''"
      :storage-label="storageLabel"
      @close="sessionsOpen = false"
      @retry="loadSessions"
      @revoke="revokeSession"
      @open-password="openPasswordDialog"
    />

    <PasswordChangeDialog
      v-if="passwordDialogOpen"
      :busy="authBusy"
      :error="passwordError"
      @close="passwordDialogOpen = false"
      @submit="handlePasswordDialogSubmit"
    />

    <ImageViewer
      v-if="viewerOpen"
      :images="viewerImages"
      :index="viewerIndex"
      :title="viewerTitle"
      :loading="viewerLoading"
      :error="viewerError"
      :can-prev="viewerCanPrev"
      :can-next="viewerCanNext"
      @close="closeViewer"
      @prev="previousImage"
      @next="nextImage"
    />
  </div>
</template>
