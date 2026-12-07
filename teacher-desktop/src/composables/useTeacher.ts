import { computed, onBeforeUnmount, ref } from 'vue'

import { ApiError, api, type NotificationCreateInput, type NotificationUpdateInput } from '@/lib/api'
import { reconnectDelaySeconds } from '@/lib/backoff'
import {
  ensureDesktopNotifications,
  pushDesktopNotification,
} from '@/lib/desktop-notifications'
import { parseDeviceBindPayload, parseTeacherGrantPayload } from '@/lib/grant'
import {
  clearPersistedServerUrl,
  loadServerUrl,
  normalizeServerUrl,
  PACKAGED_SERVER_URL,
  persistServerUrl,
  testServerConnection,
} from '@/lib/server-config'
import {
  clearTeacherCredential,
  credentialStorageLabel,
  loadTeacherCredential,
  saveTeacherCredential,
} from '@/lib/credential-store'
import {
  canEditNotification,
  canPublishNotification,
  canRevokeNotification,
  errorMessage,
  isImageAttachment,
  sortNotifications,
  toIsoUtcFromLocal,
  validateAttachmentFiles,
} from '@/lib/notification-logic'
import type {
  Attachment,
  ClassInfo,
  CurrentUser,
  DeviceInfo,
  Notification,
  NotificationPriority,
  NotificationRevision,
  NotificationStatus,
  NotificationStatusSummary,
  RealtimeEvent,
  SessionInfo,
} from '@/lib/types'

const APP_VERSION = '0.1.0'
const LIST_PAGE_LIMIT = 100
const MAX_LIST_PAGES = 200
const WS_DEBOUNCE_MS = 300

export type TeacherPhase = 'boot' | 'login' | 'change-password' | 'ready'

export interface ActivityItem {
  eventId: string
  type: string
  occurredAt: string
  version: number | null
}

export interface ViewerImage {
  attachmentId: number
  filename: string
  url: string
}

interface ToastMessage {
  kind: 'success' | 'error' | 'info'
  text: string
}

type StatusFilter = '' | NotificationStatus
type PriorityFilter = '' | NotificationPriority

function statusForFilter(value: StatusFilter): string | null {
  return value || null
}

export function useTeacher() {
  const phase = ref<TeacherPhase>('boot')
  const token = ref<string | null>(null)
  const user = ref<CurrentUser | null>(null)
  const authBusy = ref(false)
  const authError = ref<string | null>(null)
  const passwordError = ref<string | null>(null)

  const serverUrl = ref(loadServerUrl())
  const packagedServerUrl = PACKAGED_SERVER_URL
  const serverSettingsOpen = ref(false)
  const serverTestBusy = ref(false)
  const serverMessage = ref<string | null>(null)
  const serverMessageKind = ref<'success' | 'error' | 'info'>('info')

  const classes = ref<ClassInfo[]>([])
  const devices = ref<DeviceInfo[]>([])
  const deviceError = ref<string | null>(null)
  const selectedClassId = ref<number | null>(null)
  const notifications = ref<Notification[]>([])
  const listLoading = ref(false)
  const listError = ref<string | null>(null)
  const statusFilter = ref<StatusFilter>('')
  const priorityFilter = ref<PriorityFilter>('')

  const selectedId = ref<number | null>(null)
  const selected = ref<Notification | null>(null)
  const detailLoading = ref(false)
  const detailError = ref<string | null>(null)
  const revisions = ref<NotificationRevision[]>([])
  const revisionsLoading = ref(false)
  const revisionsError = ref<string | null>(null)
  const statusSummary = ref<NotificationStatusSummary | null>(null)
  const statusLoading = ref(false)
  const statusError = ref<string | null>(null)

  const busy = ref(false)
  const toast = ref<ToastMessage | null>(null)
  const now = ref(Date.now())

  const sessions = ref<SessionInfo[]>([])
  const sessionsLoading = ref(false)
  const sessionsError = ref<string | null>(null)

  const wsConnected = ref(false)
  const activity = ref<Record<number, ActivityItem[]>>({})
  const uploadProgress = ref<string | null>(null)

  const grantDialogOpen = ref(false)
  const grantBusy = ref(false)
  const grantError = ref<string | null>(null)

  const bindDialogOpen = ref(false)
  const bindBusy = ref(false)
  const bindError = ref<string | null>(null)

  const viewerOpen = ref(false)
  const viewerImages = ref<ViewerImage[]>([])
  const viewerIndex = ref(0)
  const viewerTitle = ref('')
  const viewerLoading = ref(false)
  const viewerError = ref<string | null>(null)
  const viewerCanPrev = computed(() => viewerIndex.value > 0)
  const viewerCanNext = computed(() => viewerIndex.value < viewerImages.value.length - 1)

  const storageLabel = credentialStorageLabel()
  const canEditSelected = computed(() =>
    user.value && selected.value ? canEditNotification(user.value, selected.value) : false,
  )
  const canPublishSelected = computed(() =>
    user.value && selected.value ? canPublishNotification(user.value, selected.value) : false,
  )
  const canRevokeSelected = computed(() =>
    user.value && selected.value ? canRevokeNotification(user.value, selected.value) : false,
  )
  const selectedActivity = computed<ActivityItem[]>(() => {
    const id = selectedId.value
    return id == null ? [] : [...(activity.value[id] ?? [])].reverse()
  })
  const activeClass = computed(
    () => classes.value.find((item) => item.id === selectedClassId.value) ?? null,
  )
  const activeDevice = computed(() =>
    selectedClassId.value == null
      ? null
      : devices.value.find(
          (item) => item.class_id === selectedClassId.value && item.status === 'active',
        ) ?? null,
  )

  let toastTimer: number | null = null
  let clockTimer: number | null = null
  let ws: WebSocket | null = null
  let wsConnecting = false
  let wsReconnectTimer: number | null = null
  let wsReconnectAttempt = 0
  let listDebounceTimer: number | null = null
  let detailDebounceTimer: number | null = null
  let viewerSourceId: number | null = null
  const seenEventIds = new Set<string>()

  function randomKey(): string {
    if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
      return crypto.randomUUID()
    }
    return `key-${Date.now()}-${Math.random().toString(36).slice(2)}`
  }

  function notify(kind: ToastMessage['kind'], text: string): void {
    toast.value = { kind, text }
    if (toastTimer !== null) {
      window.clearTimeout(toastTimer)
    }
    toastTimer = window.setTimeout(() => {
      toast.value = null
      toastTimer = null
    }, 4200)
  }

  function clearToast(): void {
    toast.value = null
    if (toastTimer !== null) {
      window.clearTimeout(toastTimer)
      toastTimer = null
    }
  }

  function clearPasswordError(): void {
    passwordError.value = null
  }

  function toggleServerSettings(): void {
    serverSettingsOpen.value = !serverSettingsOpen.value
    serverMessage.value = null
  }

  async function testServerUrl(value: string): Promise<void> {
    if (serverTestBusy.value) {
      return
    }
    serverTestBusy.value = true
    serverMessage.value = null
    try {
      const result = await testServerConnection(value)
      serverMessage.value = result.message
      serverMessageKind.value = result.ok ? 'success' : 'error'
    } finally {
      serverTestBusy.value = false
    }
  }

  function saveServerUrl(value: string): void {
    const normalized = normalizeServerUrl(value)
    if (!normalized) {
      serverMessage.value = '请输入以 http:// 或 https:// 开头的服务器地址'
      serverMessageKind.value = 'error'
      return
    }
    try {
      persistServerUrl(normalized)
    } catch {
      serverMessage.value = '无法保存服务器地址，请检查本机存储权限'
      serverMessageKind.value = 'error'
      return
    }
    api.setBaseUrl(normalized)
    serverUrl.value = normalized
    authError.value = null
    serverMessage.value = '服务器地址已保存'
    serverMessageKind.value = 'success'
  }

  function resetServerUrl(): void {
    clearPersistedServerUrl()
    api.setBaseUrl(PACKAGED_SERVER_URL)
    serverUrl.value = PACKAGED_SERVER_URL
    authError.value = null
    serverMessage.value = '已恢复打包默认服务器地址'
    serverMessageKind.value = 'info'
  }

  function startClock(): void {
    if (clockTimer !== null) {
      return
    }
    now.value = Date.now()
    clockTimer = window.setInterval(() => {
      now.value = Date.now()
      if (phase.value === 'ready') {
        void loadDevices()
      }
    }, 30_000)
  }

  function stopClock(): void {
    if (clockTimer !== null) {
      window.clearInterval(clockTimer)
      clockTimer = null
    }
  }

  async function forceLogin(message: string | null = null): Promise<void> {
    stopRealtime()
    stopClock()
    token.value = null
    user.value = null
    notifications.value = []
    selected.value = null
    selectedId.value = null
    classes.value = []
    devices.value = []
    deviceError.value = null
    sessions.value = []
    revisions.value = []
    statusSummary.value = null
    statusError.value = null
    statusLoading.value = false
    grantDialogOpen.value = false
    grantBusy.value = false
    grantError.value = null
    bindDialogOpen.value = false
    bindBusy.value = false
    bindError.value = null
    activity.value = {}
    seenEventIds.clear()
    clearToast()
    closeViewer()
    authError.value = message
    phase.value = 'login'
    try {
      await clearTeacherCredential()
    } catch (error) {
      console.warn('清理教师会话凭证失败', error)
    }
  }

  function handleAuthError(error: unknown): boolean {
    if (error instanceof ApiError && error.status === 401) {
      void forceLogin('会话已失效，请重新登录')
      return true
    }
    return false
  }

  async function initialize(): Promise<void> {
    startClock()
    let credential = null
    try {
      credential = await loadTeacherCredential()
    } catch (error) {
      authError.value = '无法读取本地会话，请重新登录'
      console.warn('读取教师会话失败', error)
    }
    if (!credential) {
      phase.value = 'login'
      return
    }
    token.value = credential.token
    try {
      const current = await api.getMe(credential.token)
      user.value = current
      if (current.must_change_password) {
        phase.value = 'change-password'
      } else {
        await enterReady(current)
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await forceLogin('会话已失效，请重新登录')
      } else {
        authError.value = errorMessage(error, '无法验证已有会话，请重新登录')
        phase.value = 'login'
      }
    }
  }

  async function login(username: string, password: string): Promise<void> {
    authBusy.value = true
    authError.value = null
    try {
      const result = await api.login(username.trim(), password)
      if (!result.access_token) {
        authError.value = '服务端未返回桌面端会话凭证'
        return
      }
      token.value = result.access_token
      user.value = result.user
      try {
        await saveTeacherCredential({ token: result.access_token })
      } catch (error) {
        console.warn('保存教师会话失败', error)
        notify('error', '会话已建立，但无法写入系统凭据存储')
      }
      if (result.user.must_change_password) {
        phase.value = 'change-password'
      } else {
        await enterReady(result.user)
      }
    } catch (error) {
      authError.value = errorMessage(error, '登录失败')
      if (error instanceof ApiError && error.code === 'INVALID_CREDENTIALS') {
        authError.value = '用户名或密码错误'
      } else if (error instanceof ApiError && error.status === 429) {
        authError.value = '尝试过于频繁，请稍后再试'
      }
    } finally {
      authBusy.value = false
    }
  }

  async function changePassword(currentPassword: string, newPassword: string): Promise<boolean> {
    const activeToken = token.value
    if (!activeToken) {
      authError.value = '会话已失效，请重新登录'
      return false
    }
    passwordError.value = null
    authBusy.value = true
    try {
      await api.changePassword(activeToken, currentPassword, newPassword)
    } catch (error) {
      if (!handleAuthError(error)) {
        passwordError.value = errorMessage(error, '修改密码失败')
      }
      authBusy.value = false
      return false
    }
    authBusy.value = false
    if (user.value) {
      user.value = { ...user.value, must_change_password: false }
    }
    if (phase.value === 'change-password') {
      passwordError.value = null
      if (user.value) {
        await enterReady(user.value)
      }
    } else {
      notify('success', '密码已修改，其他设备会话已撤销')
    }
    return true
  }

  async function enterReady(current: CurrentUser): Promise<void> {
    user.value = current
    phase.value = 'ready'
    authError.value = null
    startClock()
    void ensureDesktopNotifications()
    await loadClasses()
    await Promise.all([loadNotifications(), loadDevices()])
    connectRealtime()
  }

  async function logout(): Promise<void> {
    const activeToken = token.value
    if (activeToken) {
      try {
        await api.logout(activeToken)
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 401)) {
          console.warn('注销会话请求失败', error)
        }
      }
    }
    await forceLogin(null)
    phase.value = 'login'
  }

  async function loadClasses(): Promise<void> {
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    const items: ClassInfo[] = []
    let cursor: string | null = null
    try {
      for (let page = 0; page < 20; page += 1) {
        const result = await api.listClasses(activeToken, cursor, 100)
        items.push(...result.items)
        if (!result.page.has_more || !result.page.next_cursor) {
          break
        }
        cursor = result.page.next_cursor
      }
      classes.value = items.sort((left, right) => left.name.localeCompare(right.name, 'zh-CN'))
      const stored = Number(window.localStorage.getItem('class-notice:teacher-class'))
      const storedId = Number.isFinite(stored) && stored > 0 ? stored : null
      if (selectedClassId.value != null && items.some((item) => item.id === selectedClassId.value)) {
        return
      }
      if (storedId != null && items.some((item) => item.id === storedId)) {
        selectedClassId.value = storedId
      } else {
        selectedClassId.value = items[0]?.id ?? null
      }
    } catch (error) {
      if (!handleAuthError(error)) {
        listError.value = errorMessage(error, '无法加载班级范围')
      }
    }
  }

  async function loadDevices(): Promise<void> {
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    try {
      const result = await api.listDevices(activeToken, 100)
      devices.value = result.items
      deviceError.value = null
    } catch (error) {
      if (!handleAuthError(error)) {
        deviceError.value = errorMessage(error, '无法加载教室设备状态')
      }
    }
  }

  function setClassFilter(classId: number | null): void {
    selectedClassId.value = classId
    if (classId != null) {
      try {
        window.localStorage.setItem('class-notice:teacher-class', String(classId))
      } catch {
        // ignore persistence failure
      }
    }
    selected.value = null
    selectedId.value = null
    void loadNotifications()
  }

  function setStatusFilter(value: StatusFilter): void {
    statusFilter.value = value
    void loadNotifications()
  }

  function setPriorityFilter(value: PriorityFilter): void {
    priorityFilter.value = value
    void loadNotifications()
  }

  async function loadNotifications(): Promise<void> {
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    listLoading.value = true
    listError.value = null
    try {
      const collected: Notification[] = []
      let cursor: string | null = null
      for (let page = 0; page < MAX_LIST_PAGES; page += 1) {
        const result = await api.listNotifications(activeToken, {
          classId: selectedClassId.value,
          status: statusForFilter(statusFilter.value),
          priority: priorityFilter.value || null,
          includeRevoked: statusFilter.value === 'revoked',
          cursor,
          limit: LIST_PAGE_LIMIT,
        })
        collected.push(...result.items)
        if (!result.page.has_more || !result.page.next_cursor) {
          break
        }
        cursor = result.page.next_cursor
        if (page === MAX_LIST_PAGES - 1) {
          listError.value = '通知数量过多，列表未完整加载；请使用筛选条件缩小范围'
        }
      }
      const map = new Map<number, Notification>()
      for (const item of collected) {
        map.set(item.id, item)
      }
      notifications.value = sortNotifications([...map.values()])
    } catch (error) {
      if (!handleAuthError(error)) {
        listError.value = errorMessage(error, '无法加载通知列表')
      }
    } finally {
      listLoading.value = false
    }
  }

  function upsertNotification(notification: Notification): void {
    const map = new Map(notifications.value.map((item) => [item.id, item]))
    map.set(notification.id, notification)
    notifications.value = sortNotifications([...map.values()])
    if (selectedId.value === notification.id) {
      if (selected.value && selected.value.version !== notification.version) {
        closeViewer()
      }
      if (notification.status === 'revoked') {
        closeViewer()
      }
      selected.value = notification
    }
  }

  async function loadStatus(activeToken: string, notificationId: number): Promise<void> {
    statusLoading.value = true
    statusError.value = null
    try {
      const result = await api.getNotificationStatus(activeToken, notificationId)
      if (selectedId.value === notificationId) {
        statusSummary.value = result
      }
    } catch (error) {
      if (!handleAuthError(error) && selectedId.value === notificationId) {
        statusError.value = errorMessage(error, '无法加载通知状态')
      }
    } finally {
      if (selectedId.value === notificationId) {
        statusLoading.value = false
      }
    }
  }

  async function selectNotification(notificationId: number): Promise<void> {
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    selectedId.value = notificationId
    selected.value = notifications.value.find((item) => item.id === notificationId) ?? null
    detailLoading.value = true
    detailError.value = null
    revisions.value = []
    statusSummary.value = null
    statusError.value = null
    statusLoading.value = true
    try {
      const result = await api.getNotification(activeToken, notificationId)
      upsertNotification(result)
      selected.value = result
    } catch (error) {
      if (!handleAuthError(error)) {
        detailError.value = errorMessage(error, '无法加载通知详情')
      }
    } finally {
      detailLoading.value = false
    }
    await loadStatus(activeToken, notificationId)
  }

  async function refreshSelected(): Promise<void> {
    const activeToken = token.value
    const notificationId = selectedId.value
    if (!activeToken || notificationId == null) {
      return
    }
    detailLoading.value = true
    detailError.value = null
    try {
      const result = await api.getNotification(activeToken, notificationId)
      upsertNotification(result)
      selected.value = result
    } catch (error) {
      if (!handleAuthError(error)) {
        detailError.value = errorMessage(error, '无法刷新通知详情')
      }
    } finally {
      detailLoading.value = false
    }
    await loadStatus(activeToken, notificationId)
  }

  async function createNotification(input: NotificationCreateInput): Promise<Notification | null> {
    const activeToken = token.value
    if (!activeToken) {
      return null
    }
    busy.value = true
    try {
      const result = await api.createNotification(activeToken, input)
      upsertNotification(result)
      selectedId.value = result.id
      selected.value = result
      void loadStatus(activeToken, result.id)
      notify('success', '草稿已创建，可继续上传图片或发布')
      return result
    } catch (error) {
      if (!handleAuthError(error)) {
        notify('error', errorMessage(error, '创建通知失败'))
      }
      return null
    } finally {
      busy.value = false
    }
  }

  async function updateNotification(input: NotificationUpdateInput): Promise<Notification | null> {
    const activeToken = token.value
    const current = selected.value
    if (!activeToken || !current) {
      return null
    }
    busy.value = true
    try {
      const result = await api.updateNotification(activeToken, current.id, input)
      upsertNotification(result)
      selected.value = result
      void loadStatus(activeToken, result.id)
      notify('success', `已保存为版本 ${result.version}`)
      return result
    } catch (error) {
      if (!handleAuthError(error)) {
        notify('error', errorMessage(error, '保存通知失败'))
      }
      return null
    } finally {
      busy.value = false
    }
  }

  async function publishNotification(publishAtLocal: string | null): Promise<void> {
    const activeToken = token.value
    const current = selected.value
    if (!activeToken || !current) {
      return
    }
    let publishAt: string | null = null
    if (publishAtLocal) {
      publishAt = toIsoUtcFromLocal(publishAtLocal)
      if (!publishAt) {
        notify('error', '定时发布时间格式不正确')
        return
      }
      if (Date.parse(publishAt) <= Date.now()) {
        notify('error', '定时发布时间必须晚于当前时间')
        return
      }
    }
    busy.value = true
    try {
      const result = await api.publishNotification(activeToken, current.id, publishAt)
      upsertNotification(result)
      selected.value = result
      void loadStatus(activeToken, result.id)
      notify(
        'success',
        result.status === 'draft' ? '已设置定时发布' : '通知已发布',
      )
      await loadNotifications()
    } catch (error) {
      if (!handleAuthError(error)) {
        notify('error', errorMessage(error, '发布通知失败'))
      }
    } finally {
      busy.value = false
    }
  }

  async function revokeNotification(reason: string | null): Promise<boolean> {
    const activeToken = token.value
    const current = selected.value
    if (!activeToken || !current) {
      return false
    }
    busy.value = true
    try {
      const result = await api.revokeNotification(activeToken, current.id, reason)
      upsertNotification(result)
      selected.value = result
      void loadStatus(activeToken, result.id)
      notify('success', '通知已撤销')
      await loadNotifications()
      return true
    } catch (error) {
      if (!handleAuthError(error)) {
        notify('error', errorMessage(error, '撤销通知失败'))
      }
      return false
    } finally {
      busy.value = false
    }
  }

  async function acknowledgeNotification(): Promise<boolean> {
    const activeToken = token.value
    const current = selected.value
    if (!activeToken || !current) {
      return false
    }
    busy.value = true
    try {
      await api.acknowledge(activeToken, current.id, randomKey())
      notify('success', '已确认该通知版本')
      await refreshSelected()
      await loadNotifications()
      return true
    } catch (error) {
      if (!handleAuthError(error)) {
        if (error instanceof ApiError && error.status === 409) {
          notify('info', '该版本已被其他教师首次确认')
          await refreshSelected()
        } else {
          notify('error', errorMessage(error, '确认通知失败'))
        }
      }
      return false
    } finally {
      busy.value = false
    }
  }

  async function forwardNotification(note: string | null): Promise<boolean> {
    const activeToken = token.value
    const current = selected.value
    if (!activeToken || !current) {
      return false
    }
    busy.value = true
    try {
      await api.forward(activeToken, current.id, randomKey(), note)
      notify('success', '已记录转告')
      await refreshSelected()
      return true
    } catch (error) {
      if (!handleAuthError(error)) {
        if (error instanceof ApiError && error.status === 403) {
          notify('error', '只有该版本首次确认者可以转告')
        } else {
          notify('error', errorMessage(error, '转告失败'))
        }
      }
      return false
    } finally {
      busy.value = false
    }
  }

  async function uploadFiles(files: File[]): Promise<void> {
    const activeToken = token.value
    const current = selected.value
    if (!activeToken || !current || files.length === 0) {
      return
    }
    const errors = validateAttachmentFiles(files, current.attachments)
    if (errors.length > 0) {
      notify('error', errors.join('；'))
      return
    }
    busy.value = true
    uploadProgress.value = `正在上传 0/${files.length}`
    let uploaded = 0
    const failures: string[] = []
    for (const file of files) {
      try {
        await api.uploadAttachment(activeToken, current.id, current.version, file)
        uploaded += 1
        uploadProgress.value = `正在上传 ${uploaded}/${files.length}`
      } catch (error) {
        if (handleAuthError(error)) {
          break
        }
        failures.push(`${file.name}：${errorMessage(error, '上传失败')}`)
      }
    }
    uploadProgress.value = null
    busy.value = false
    await refreshSelected()
    if (failures.length > 0) {
      notify('error', failures.join('；'))
    } else {
      notify('success', `已上传 ${uploaded} 张图片`)
    }
  }

  function openGrantDialog(): void {
    grantError.value = null
    grantDialogOpen.value = true
  }

  function closeGrantDialog(): void {
    if (grantBusy.value) {
      return
    }
    grantDialogOpen.value = false
    grantError.value = null
  }

  function openBindDialog(): void {
    bindError.value = null
    bindDialogOpen.value = true
  }

  function closeBindDialog(): void {
    if (bindBusy.value) {
      return
    }
    bindDialogOpen.value = false
    bindError.value = null
  }

  async function bindClassroomDevice(
    rawPayload: string,
    classId: number,
  ): Promise<boolean> {
    const activeToken = token.value
    if (!activeToken) {
      return false
    }
    const parsed = parseDeviceBindPayload(rawPayload)
    if (!parsed.ok) {
      bindError.value = parsed.error
      return false
    }
    bindBusy.value = true
    bindError.value = null
    try {
      const result = await api.bindDevice(
        activeToken,
        parsed.enrollmentId,
        parsed.pairingCode,
        classId,
      )
      bindDialogOpen.value = false
      notify('success', `设备已绑定到班级 #${result.class_id ?? classId}`)
      await Promise.all([loadClasses(), loadDevices()])
      return true
    } catch (error) {
      if (!handleAuthError(error)) {
        const message = errorMessage(error, '绑定教室设备失败')
        bindError.value = message
        notify('error', message)
      }
      return false
    } finally {
      bindBusy.value = false
    }
  }

  async function grantDeviceAccess(rawPayload: string): Promise<boolean> {
    const activeToken = token.value
    if (!activeToken) {
      return false
    }
    const parsed = parseTeacherGrantPayload(rawPayload)
    if (!parsed.ok) {
      grantError.value = parsed.error
      return false
    }
    grantBusy.value = true
    grantError.value = null
    try {
      const result = await api.grantDeviceAccess(
        activeToken,
        parsed.enrollmentId,
        parsed.pairingCode,
      )
      grantDialogOpen.value = false
      notify('success', `已获得班级 #${result.class_id} 的设备授权`)
      await loadClasses()
      await loadNotifications()
      return true
    } catch (error) {
      if (!handleAuthError(error)) {
        const message = errorMessage(error, '设备授权失败')
        grantError.value = message
        notify('error', message)
      }
      return false
    } finally {
      grantBusy.value = false
    }
  }

  async function loadRevisions(): Promise<void> {
    const activeToken = token.value
    const notificationId = selectedId.value
    if (!activeToken || notificationId == null) {
      return
    }
    revisionsLoading.value = true
    revisionsError.value = null
    try {
      const result = await api.getNotificationHistory(activeToken, notificationId)
      revisions.value = [...result.items].sort((left, right) => right.version - left.version)
    } catch (error) {
      if (!handleAuthError(error)) {
        revisionsError.value = errorMessage(error, '无法加载版本历史')
      }
    } finally {
      revisionsLoading.value = false
    }
  }

  async function loadSessions(): Promise<void> {
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    sessionsLoading.value = true
    sessionsError.value = null
    try {
      const result = await api.listSessions(activeToken)
      sessions.value = result.items
    } catch (error) {
      if (!handleAuthError(error)) {
        sessionsError.value = errorMessage(error, '无法加载会话列表')
      }
    } finally {
      sessionsLoading.value = false
    }
  }

  async function revokeSession(sessionId: number): Promise<void> {
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    try {
      await api.revokeSession(activeToken, sessionId)
      notify('success', '会话已撤销')
      await loadSessions()
    } catch (error) {
      if (!handleAuthError(error)) {
        notify('error', errorMessage(error, '撤销会话失败'))
      }
    }
  }

  async function openViewer(notification: Notification): Promise<void> {
    const activeToken = token.value
    if (!activeToken || viewerLoading.value) {
      return
    }
    const images = notification.attachments.filter(isImageAttachment)
    if (images.length === 0) {
      notify('info', '该通知没有可查看的图片')
      return
    }
    closeViewer()
    viewerLoading.value = true
    viewerError.value = null
    viewerTitle.value = notification.title
    viewerSourceId = notification.id
    const loaded: ViewerImage[] = []
    for (const attachment of images) {
      try {
        const blob = await api.fetchAttachmentBlob(activeToken, attachment.id)
        if (!blob.type.startsWith('image/')) {
          throw new Error('附件内容不是图片')
        }
        loaded.push({
          attachmentId: attachment.id,
          filename: attachment.original_filename,
          url: URL.createObjectURL(blob),
        })
      } catch (error) {
        if (handleAuthError(error)) {
          viewerLoading.value = false
          return
        }
        viewerError.value = errorMessage(error, '部分图片加载失败')
      }
    }
    viewerLoading.value = false
    if (loaded.length === 0) {
      notify('error', viewerError.value ?? '图片加载失败')
      viewerError.value = null
      return
    }
    viewerImages.value = loaded
    viewerIndex.value = 0
    viewerOpen.value = true
  }

  function closeViewer(): void {
    for (const image of viewerImages.value) {
      URL.revokeObjectURL(image.url)
    }
    viewerImages.value = []
    viewerIndex.value = 0
    viewerOpen.value = false
    viewerLoading.value = false
    viewerError.value = null
    viewerSourceId = null
  }

  function previousImage(): void {
    if (viewerIndex.value > 0) {
      viewerIndex.value -= 1
    }
  }

  function nextImage(): void {
    if (viewerIndex.value < viewerImages.value.length - 1) {
      viewerIndex.value += 1
    }
  }

  function addActivity(event: RealtimeEvent): void {
    const notificationId = event.payload.notification_id
    if (typeof notificationId !== 'number') {
      return
    }
    if (seenEventIds.has(event.event_id)) {
      return
    }
    seenEventIds.add(event.event_id)
    const item: ActivityItem = {
      eventId: event.event_id,
      type: event.event_type,
      occurredAt: event.occurred_at,
      version:
        typeof event.payload.notification_version === 'number'
          ? event.payload.notification_version
          : null,
    }
    const existing = activity.value[notificationId] ?? []
    activity.value = {
      ...activity.value,
      [notificationId]: [...existing, item].slice(-30),
    }
  }

  function scheduleListRefresh(): void {
    if (listDebounceTimer !== null) {
      return
    }
    listDebounceTimer = window.setTimeout(() => {
      listDebounceTimer = null
      void loadNotifications()
    }, WS_DEBOUNCE_MS)
  }

  function scheduleDetailRefresh(notificationId: number): void {
    if (selectedId.value !== notificationId) {
      return
    }
    if (detailDebounceTimer !== null) {
      window.clearTimeout(detailDebounceTimer)
    }
    detailDebounceTimer = window.setTimeout(() => {
      detailDebounceTimer = null
      if (viewerOpen.value && viewerSourceId === notificationId) {
        // 版本刷新由 refreshSelected 后的 upsert 处理。
      }
      void refreshSelected()
    }, WS_DEBOUNCE_MS)
  }

  const DESKTOP_EVENT_LABEL: Record<string, string> = {
    'notification.published': '通知已发布',
    'notification.updated': '通知已更新',
    'notification.revoked': '通知已撤销',
    'notification.acknowledged': '通知已确认',
    'notification.forwarded': '通知已转告',
  }

  function maybePushDesktopNotification(event: RealtimeEvent): void {
    const label = DESKTOP_EVENT_LABEL[event.event_type]
    const notificationId = event.payload.notification_id
    if (!label || typeof notificationId !== 'number') {
      return
    }
    if (!document.hidden && document.hasFocus()) {
      return
    }
    const current = notifications.value.find((item) => item.id === notificationId)
    const fallback = current?.title ?? `通知 #${notificationId}`
    window.setTimeout(() => {
      const latest = notifications.value.find((item) => item.id === notificationId)
      void pushDesktopNotification(`班级通知 · ${label}`, latest?.title ?? fallback)
    }, 600)
  }

  function handleEvent(event: RealtimeEvent): void {
    const firstSeen = !seenEventIds.has(event.event_id)
    addActivity(event)
    if (firstSeen) {
      maybePushDesktopNotification(event)
    }
    if (event.event_type.startsWith('notification.')) {
      const notificationId = event.payload.notification_id
      scheduleListRefresh()
      if (typeof notificationId === 'number') {
        scheduleDetailRefresh(notificationId)
      }
    }
    if (event.event_type.startsWith('device.')) {
      void loadDevices()
    }
  }

  function stopRealtime(): void {
    if (wsReconnectTimer !== null) {
      window.clearTimeout(wsReconnectTimer)
      wsReconnectTimer = null
    }
    if (listDebounceTimer !== null) {
      window.clearTimeout(listDebounceTimer)
      listDebounceTimer = null
    }
    if (detailDebounceTimer !== null) {
      window.clearTimeout(detailDebounceTimer)
      detailDebounceTimer = null
    }
    const socket = ws
    ws = null
    wsConnected.value = false
    if (socket) {
      socket.onclose = null
      socket.onerror = null
      socket.onmessage = null
      socket.onopen = null
      try {
        socket.close()
      } catch {
        // ignore
      }
    }
  }

  function scheduleReconnect(): void {
    if (phase.value !== 'ready' || wsReconnectTimer !== null) {
      return
    }
    const delay = reconnectDelaySeconds(wsReconnectAttempt)
    wsReconnectAttempt += 1
    wsReconnectTimer = window.setTimeout(() => {
      wsReconnectTimer = null
      void connectRealtime()
    }, delay * 1000)
  }

  async function connectRealtime(): Promise<void> {
    if (phase.value !== 'ready' || ws || wsConnecting) {
      return
    }
    const activeToken = token.value
    if (!activeToken) {
      return
    }
    wsConnecting = true
    try {
      const ticket = await api.getWsTicket(activeToken)
      if (phase.value !== 'ready' || ws) {
        return
      }
      const socket = new WebSocket(ticket.ws_url)
      ws = socket
      socket.onopen = () => {
        socket.send(
          JSON.stringify({
            type: 'auth',
            ticket: ticket.ticket,
            client: 'teacher',
            client_version: APP_VERSION,
            last_cursor: 0,
          }),
        )
      }
      socket.onmessage = (message) => {
        if (typeof message.data !== 'string') {
          return
        }
        let payload: { type?: string; event?: RealtimeEvent } = {}
        try {
          payload = JSON.parse(message.data) as typeof payload
        } catch {
          return
        }
        if (payload.type === 'auth.ok') {
          wsConnected.value = true
          wsReconnectAttempt = 0
          return
        }
        if (payload.type === 'event' && payload.event) {
          handleEvent(payload.event)
          return
        }
        if (payload.type === 'error') {
          try {
            socket.close()
          } catch {
            // ignore
          }
        }
      }
      socket.onerror = () => {
        try {
          socket.close()
        } catch {
          // ignore
        }
      }
      socket.onclose = () => {
        if (ws === socket) {
          ws = null
          wsConnected.value = false
          scheduleReconnect()
        }
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await forceLogin('会话已失效，请重新登录')
        return
      }
      scheduleReconnect()
    } finally {
      wsConnecting = false
    }
  }

  onBeforeUnmount(() => {
    stopRealtime()
    stopClock()
    closeViewer()
    if (toastTimer !== null) {
      window.clearTimeout(toastTimer)
    }
  })

  void initialize()

  return {
    phase,
    user,
    token,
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
    loadDevices,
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
    notify,
    clearToast,
    clearPasswordError,
    toggleServerSettings,
    testServerUrl,
    saveServerUrl,
    resetServerUrl,
  }
}
