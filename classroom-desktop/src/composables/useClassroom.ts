import QRCode from 'qrcode'
import { computed, onBeforeUnmount, ref, watch } from 'vue'

import { ApiError, api } from '@/lib/api'
import { reconnectDelaySeconds } from '@/lib/backoff'
import { openCache, type CacheAdapter, type CacheMode } from '@/lib/cache'
import {
  clearCredentialRecord,
  credentialStorageLabel,
  loadCredentialRecord,
  newInstallationId,
  saveCredentialRecord,
} from '@/lib/credential-store'
import {
  currentNotifications,
  isAttachmentImage,
  isCurrent,
  parseServerTimestamp,
  selectMainNotification,
  sortHistory,
} from '@/lib/notification-logic'
import {
  clearPersistedServerUrl,
  loadServerUrl,
  normalizeServerUrl,
  PACKAGED_SERVER_URL,
  persistServerUrl,
  testServerConnection,
} from '@/lib/server-config'
import { playImportantTone } from '@/lib/sound'
import type {
  ClassroomCacheState,
  DeviceCredentialRecord,
  EnrollmentSession,
  Notification,
  NotificationPage,
  SyncChange,
  TeacherGrantCode,
} from '@/lib/types'

const APP_VERSION = '0.1.0'
const HEARTBEAT_INTERVAL_MS = 20_000
const ENROLLMENT_POLL_MS = 2_000
const SYNC_DEBOUNCE_MS = 350
const MAX_PAGINATION_PAGES = 200

export type ClassroomPhase = 'boot' | 'unpaired' | 'pairing' | 'active'

export interface ViewerImage {
  attachmentId: number
  filename: string
  url: string
}

interface ChangesPage {
  changes: SyncChange[]
  nextCursor: number
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    if (error.status === 503 && error.code === 'PAIRING_POLICY_NOT_CONFIGURED') {
      return '服务端尚未配置配对码有效期，请联系管理员配置 PAIRING_CODE_TTL_SECONDS'
    }
    if (error.status === 429) {
      return '操作过于频繁，请稍后再试'
    }
    return error.message
  }
  if (error instanceof TypeError) {
    return '无法连接服务器，请检查网络和 API 地址'
  }
  if (error instanceof Error && error.message) {
    return error.message
  }
  return fallback
}

export function useClassroom() {
  const phase = ref<ClassroomPhase>('boot')
  const pairingError = ref<string | null>(null)
  const syncError = ref<string | null>(null)
  const serverUrl = ref(loadServerUrl())
  const packagedServerUrl = PACKAGED_SERVER_URL
  const serverSettingsOpen = ref(false)
  const serverTestBusy = ref(false)
  const serverMessage = ref<string | null>(null)
  const serverMessageKind = ref<'success' | 'error' | 'info'>('info')
  const credential = ref<DeviceCredentialRecord | null>(null)
  const enrollment = ref<EnrollmentSession | null>(null)
  const qrDataUrl = ref<string | null>(null)
  const classId = ref<number | null>(null)
  const devicePublicId = ref<string | null>(null)

  const notifications = ref<Record<string, Notification>>({})
  const syncCursor = ref(0)
  const lastSyncAt = ref<string | null>(null)
  const reportedEvents = ref<Set<string>>(new Set())
  const cacheLoaded = ref(false)
  const cacheMode = ref<CacheMode>('memory')
  const cacheLabel = ref('正在检查本地缓存')

  const now = ref(Date.now())
  const online = ref(true)
  const realtime = ref(false)
  const syncing = ref(false)

  const viewerOpen = ref(false)
  const viewerImages = ref<ViewerImage[]>([])
  const viewerIndex = ref(0)
  const viewerTitle = ref('')
  const viewerLoading = ref(false)
  const viewerError = ref<string | null>(null)
  const mediaMessage = ref<string | null>(null)

  const grantDialogOpen = ref(false)
  const grantCode = ref<TeacherGrantCode | null>(null)
  const grantQrDataUrl = ref<string | null>(null)
  const grantLoading = ref(false)
  const grantError = ref<string | null>(null)

  let cacheAdapter: CacheAdapter | null = null
  let stopped = true
  let clockTimer: number | null = null
  let heartbeatTimer: number | null = null
  let syncDebounceTimer: number | null = null
  let enrollmentPollTimer: number | null = null
  let enrollmentPollActive = false
  let syncInFlight = false
  let syncAgain = false
  let ws: WebSocket | null = null
  let wsAuthenticated = false
  let wsConnecting = false
  let wsAuthTimer: number | null = null
  let wsReconnectTimer: number | null = null
  let wsReconnectAttempt = 0
  let displayedTimer: number | null = null
  let viewerSourceId: number | null = null
  let viewerSourceVersion: number | null = null
  let viewerCloseWhenStale = false
  let baselineReady = false
  const knownNotificationIds = new Set<number>()
  const autoViewerAttempts = new Set<string>()

  const currentList = computed(() => currentNotifications(Object.values(notifications.value), now.value))
  const mainNotification = computed(() => selectMainNotification(currentList.value, now.value))
  const secondaryNotifications = computed(() =>
    currentList.value.filter((item) => item.id !== mainNotification.value?.id),
  )
  const historyItems = computed(() => sortHistory(Object.values(notifications.value)).slice(0, 120))
  const hasCachedNotifications = computed(() => Object.keys(notifications.value).length > 0)
  const enrollmentRemaining = computed(() => {
    if (!enrollment.value) {
      return 0
    }
    const expiresAt = parseServerTimestamp(enrollment.value.expires_at)
    if (expiresAt === null) {
      return 0
    }
    return Math.max(0, Math.floor((expiresAt - now.value) / 1000))
  })
  const grantRemaining = computed(() => {
    if (!grantCode.value) {
      return 0
    }
    const expiresAt = parseServerTimestamp(grantCode.value.expires_at)
    if (expiresAt === null) {
      return 0
    }
    return Math.max(0, Math.floor((expiresAt - now.value) / 1000))
  })
  const storageLabel = credentialStorageLabel()
  const viewerCanPrev = computed(() => viewerIndex.value > 0)
  const viewerCanNext = computed(() => viewerIndex.value < viewerImages.value.length - 1)

  function currentToken(): string | null {
    return credential.value?.enrollmentSecret ?? null
  }

  function markOnline(): void {
    online.value = true
  }

  function markNetworkFailure(error: unknown): void {
    if (error instanceof TypeError) {
      online.value = false
    }
  }

  async function saveCache(): Promise<void> {
    if (!cacheAdapter) {
      return
    }
    const state: ClassroomCacheState = {
      schemaVersion: 1,
      classId: classId.value,
      notifications: notifications.value,
      syncCursor: syncCursor.value,
      lastSyncAt: lastSyncAt.value,
      reportedEvents: [...reportedEvents.value],
      updatedAt: new Date().toISOString(),
    }
    try {
      await cacheAdapter.save(state)
    } catch (error) {
      console.warn('保存本地缓存失败', error)
    }
  }

  async function loadCacheForClass(boundClassId: number): Promise<void> {
    notifications.value = {}
    syncCursor.value = 0
    lastSyncAt.value = null
    reportedEvents.value = new Set()
    if (!cacheAdapter) {
      cacheLoaded.value = true
      return
    }
    try {
      const loaded = await cacheAdapter.load()
      if (loaded && (loaded.classId === null || loaded.classId === boundClassId)) {
        notifications.value = loaded.notifications
        syncCursor.value = Math.max(0, loaded.syncCursor)
        lastSyncAt.value = loaded.lastSyncAt
        reportedEvents.value = new Set(loaded.reportedEvents)
      }
    } catch (error) {
      console.warn('读取本地缓存失败', error)
    }
    cacheLoaded.value = true
  }

  async function initialize(): Promise<void> {
    now.value = Date.now()
    if (clockTimer === null) {
      clockTimer = window.setInterval(() => {
        now.value = Date.now()
      }, 1000)
    }
    try {
      cacheAdapter = await openCache()
      cacheMode.value = cacheAdapter.mode
      cacheLabel.value = cacheAdapter.label
    } catch (error) {
      cacheAdapter = null
      cacheMode.value = 'memory'
      cacheLabel.value = '本地缓存不可用'
      console.warn('初始化缓存失败', error)
    }

    let record: DeviceCredentialRecord | null = null
    try {
      record = await loadCredentialRecord()
    } catch (error) {
      pairingError.value = '无法读取设备凭证，请检查系统凭据存储权限'
      console.warn('读取设备凭证失败', error)
    }
    credential.value = record

    if (record?.enrollmentSecret && record.classId != null) {
      classId.value = record.classId
      devicePublicId.value = record.devicePublicId ?? null
      await loadCacheForClass(record.classId)
      phase.value = 'active'
      void startActive()
      return
    }

    if (record?.enrollmentId && record.enrollmentSecret && record.enrollmentQrPayload) {
      enrollment.value = {
        enrollment_id: record.enrollmentId,
        enrollment_secret: record.enrollmentSecret,
        qr_payload: record.enrollmentQrPayload,
        expires_at: record.enrollmentExpiresAt ?? new Date().toISOString(),
        status: 'pending',
      }
      phase.value = 'pairing'
      await renderQr(record.enrollmentQrPayload)
      startEnrollmentPolling()
      return
    }

    phase.value = 'unpaired'
  }

  async function renderQr(payload: string): Promise<void> {
    try {
      qrDataUrl.value = await QRCode.toDataURL(payload, {
        errorCorrectionLevel: 'M',
        margin: 2,
        width: 360,
        color: { dark: '#17201d', light: '#ffffff' },
      })
    } catch (error) {
      qrDataUrl.value = null
      pairingError.value = `二维码生成失败：${errorMessage(error, '未知错误')}`
    }
  }

  async function generateGrantCode(): Promise<void> {
    const token = currentToken()
    if (!token) {
      grantError.value = '设备尚未绑定，无法生成教师授权码'
      return
    }
    grantLoading.value = true
    grantError.value = null
    try {
      const code = await api.createTeacherGrantCode(token)
      grantCode.value = code
      grantQrDataUrl.value = await QRCode.toDataURL(code.qr_payload, {
        errorCorrectionLevel: 'M',
        margin: 2,
        width: 320,
        color: { dark: '#17201d', light: '#ffffff' },
      })
      markOnline()
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await handleCredentialRevoked()
        return
      }
      markNetworkFailure(error)
      grantError.value = errorMessage(error, '无法生成教师授权码')
    } finally {
      grantLoading.value = false
    }
  }

  async function openGrantDialog(): Promise<void> {
    grantDialogOpen.value = true
    if (!grantCode.value || grantRemaining.value <= 0) {
      await generateGrantCode()
    }
  }

  function closeGrantDialog(): void {
    grantDialogOpen.value = false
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

  async function resetEnrollmentForServerChange(): Promise<void> {
    stopEnrollmentPolling()
    enrollment.value = null
    qrDataUrl.value = null
    pairingError.value = null
    phase.value = 'unpaired'
    notifications.value = {}
    syncCursor.value = 0
    lastSyncAt.value = null
    reportedEvents.value = new Set()
    if (cacheAdapter) {
      try {
        await cacheAdapter.clear()
      } catch (error) {
        console.warn('清理旧服务器的本地缓存失败', error)
      }
    }
    if (credential.value && credential.value.classId == null) {
      const installationId = credential.value.installationId
      credential.value = { installationId }
      try {
        await saveCredentialRecord(credential.value)
      } catch (error) {
        console.warn('清理旧服务器的配对凭证失败', error)
      }
    }
  }

  async function saveServerUrl(value: string): Promise<void> {
    if (phase.value === 'active') {
      serverMessage.value = '设备已绑定，不能在此更改服务器地址'
      serverMessageKind.value = 'error'
      return
    }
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
    const wasPairing = phase.value === 'pairing'
    api.setBaseUrl(normalized)
    serverUrl.value = normalized
    serverMessage.value = wasPairing
      ? '服务器地址已保存，请重新生成配对二维码'
      : '服务器地址已保存'
    serverMessageKind.value = 'success'
    await resetEnrollmentForServerChange()
  }

  async function resetServerUrl(): Promise<void> {
    if (phase.value === 'active') {
      serverMessage.value = '设备已绑定，不能在此更改服务器地址'
      serverMessageKind.value = 'error'
      return
    }
    const wasPairing = phase.value === 'pairing'
    clearPersistedServerUrl()
    api.setBaseUrl(PACKAGED_SERVER_URL)
    serverUrl.value = PACKAGED_SERVER_URL
    serverMessage.value = wasPairing
      ? '已恢复打包默认服务器地址，请重新生成配对二维码'
      : '已恢复打包默认服务器地址'
    serverMessageKind.value = 'info'
    await resetEnrollmentForServerChange()
  }

  async function beginPairing(): Promise<void> {
    stopEnrollmentPolling()
    pairingError.value = null
    qrDataUrl.value = null
    enrollment.value = null
    phase.value = 'pairing'
    const installationId = credential.value?.installationId ?? newInstallationId()
    try {
      const session = await api.createEnrollment(installationId, APP_VERSION)
      credential.value = {
        installationId,
        enrollmentId: session.enrollment_id,
        enrollmentSecret: session.enrollment_secret,
        enrollmentQrPayload: session.qr_payload,
        enrollmentExpiresAt: session.expires_at,
      }
      await saveCredentialRecord(credential.value)
      enrollment.value = session
      await renderQr(session.qr_payload)
      markOnline()
      startEnrollmentPolling()
    } catch (error) {
      phase.value = 'unpaired'
      markNetworkFailure(error)
      pairingError.value = errorMessage(error, '无法创建配对会话')
    }
  }

  function stopEnrollmentPolling(): void {
    enrollmentPollActive = false
    if (enrollmentPollTimer !== null) {
      window.clearTimeout(enrollmentPollTimer)
      enrollmentPollTimer = null
    }
  }

  function startEnrollmentPolling(): void {
    stopEnrollmentPolling()
    enrollmentPollActive = true
    const poll = async () => {
      if (!enrollmentPollActive || phase.value !== 'pairing') {
        return
      }
      const record = credential.value
      if (!record?.enrollmentId || !record.enrollmentSecret) {
        return
      }
      try {
        const status = await api.getEnrollmentStatus(record.enrollmentId, record.enrollmentSecret)
        markOnline()
        if (status.status === 'bound') {
          const device = status.device
          if (!device || device.class_id == null) {
            pairingError.value = '绑定状态缺少班级信息，请联系管理员'
            stopEnrollmentPolling()
            return
          }
          stopEnrollmentPolling()
          pairingError.value = null
          enrollment.value = null
          qrDataUrl.value = null
          credential.value = {
            installationId: record.installationId,
            enrollmentId: record.enrollmentId,
            enrollmentSecret: record.enrollmentSecret,
            classId: device.class_id,
            devicePublicId: device.public_id,
          }
          await saveCredentialRecord(credential.value)
          classId.value = device.class_id
          devicePublicId.value = device.public_id
          await loadCacheForClass(device.class_id)
          phase.value = 'active'
          void startActive()
          return
        }
        if (status.status === 'expired' || status.status === 'revoked') {
          stopEnrollmentPolling()
          pairingError.value =
            status.status === 'expired'
              ? '配对码已过期，请重新生成二维码'
              : '配对会话已失效，请重新生成二维码'
          if (enrollment.value) {
            enrollment.value = { ...enrollment.value, status: status.status }
          }
          return
        }
        pairingError.value = null
        enrollmentPollTimer = window.setTimeout(poll, ENROLLMENT_POLL_MS)
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          stopEnrollmentPolling()
          phase.value = 'unpaired'
          pairingError.value = '配对会话凭证无效，请重新生成二维码'
          return
        }
        markNetworkFailure(error)
        pairingError.value = errorMessage(error, '查询配对状态失败，正在重试')
        enrollmentPollTimer = window.setTimeout(poll, 3000)
      }
    }
    void poll()
  }

  async function startActive(): Promise<void> {
    stopped = false
    phase.value = 'active'
    online.value = typeof navigator === 'undefined' ? true : navigator.onLine
    startHeartbeatLoop()
    connectRealtime()
    const mode = Object.keys(notifications.value).length > 0 ? 'incremental' : 'full'
    await syncNow(mode)
  }

  function stopActive(): void {
    stopped = true
    if (heartbeatTimer !== null) {
      window.clearInterval(heartbeatTimer)
      heartbeatTimer = null
    }
    if (syncDebounceTimer !== null) {
      window.clearTimeout(syncDebounceTimer)
      syncDebounceTimer = null
    }
    if (displayedTimer !== null) {
      window.clearTimeout(displayedTimer)
      displayedTimer = null
    }
    closeRealtime()
    closeViewer()
  }

  function startHeartbeatLoop(): void {
    if (heartbeatTimer !== null) {
      window.clearInterval(heartbeatTimer)
    }
    heartbeatTimer = window.setInterval(() => {
      void heartbeat()
    }, HEARTBEAT_INTERVAL_MS)
    void heartbeat()
  }

  async function heartbeat(): Promise<void> {
    if (stopped || phase.value !== 'active') {
      return
    }
    const token = currentToken()
    if (!token) {
      return
    }
    try {
      if (ws && ws.readyState === WebSocket.OPEN && wsAuthenticated) {
        ws.send(JSON.stringify({ type: 'heartbeat' }))
      } else {
        await api.heartbeat(token)
      }
      markOnline()
      if (!wsAuthenticated) {
        requestSync()
      }
    } catch (error) {
      markNetworkFailure(error)
      if (error instanceof ApiError && error.status === 401) {
        await handleCredentialRevoked()
      }
    }
  }

  function requestSync(): void {
    if (stopped || phase.value !== 'active') {
      return
    }
    if (syncDebounceTimer !== null) {
      return
    }
    syncDebounceTimer = window.setTimeout(() => {
      syncDebounceTimer = null
      void syncNow('incremental')
    }, SYNC_DEBOUNCE_MS)
  }

  async function fetchAllNotifications(
    token: string,
    kind: 'active' | 'history',
  ): Promise<Notification[]> {
    const items: Notification[] = []
    let cursor: string | null = null
    for (let page = 0; page < MAX_PAGINATION_PAGES; page += 1) {
      const response: NotificationPage =
        kind === 'active'
          ? await api.getActiveNotifications(token, cursor, 200)
          : await api.getNotificationHistory(token, cursor, 200)
      items.push(...response.items)
      if (!response.page.has_more || !response.page.next_cursor) {
        break
      }
      cursor = response.page.next_cursor
    }
    return items
  }

  async function fetchAllChanges(token: string, startCursor: number): Promise<ChangesPage> {
    const changes: SyncChange[] = []
    let since = Math.max(0, startCursor)
    let nextCursor = since
    for (let page = 0; page < MAX_PAGINATION_PAGES; page += 1) {
      const response = await api.getChanges(token, since, 200)
      changes.push(...response.changes)
      nextCursor = response.next_cursor
      if (!response.has_more) {
        break
      }
      since = response.next_cursor
    }
    return { changes, nextCursor }
  }

  async function syncNow(mode: 'full' | 'incremental'): Promise<void> {
    if (stopped || phase.value !== 'active') {
      return
    }
    const token = currentToken()
    const boundClassId = classId.value
    if (!token || boundClassId == null) {
      return
    }
    if (syncInFlight) {
      syncAgain = true
      return
    }
    syncInFlight = true
    syncing.value = true
    let retryFull = false
    try {
      const state = await api.getSyncState(token)
      markOnline()
      if (state.class_id !== boundClassId) {
        throw new Error('服务端返回的班级与设备绑定班级不一致，请重新配对')
      }

      let nextCursor = syncCursor.value
      if (mode === 'full' || Object.keys(notifications.value).length === 0) {
        const [history, active] = await Promise.all([
          fetchAllNotifications(token, 'history'),
          fetchAllNotifications(token, 'active'),
        ])
        const map: Record<string, Notification> = {}
        for (const item of history) {
          map[String(item.id)] = item
        }
        for (const item of active) {
          map[String(item.id)] = item
        }
        notifications.value = map
        nextCursor = Math.max(0, state.cursor)
      } else {
        const changes = await fetchAllChanges(token, syncCursor.value)
        const map: Record<string, Notification> = { ...notifications.value }
        for (const change of changes.changes) {
          if (change.entity_type === 'notification' && change.operation === 'revoke') {
            const existing = map[String(change.entity_id)]
            if (existing) {
              map[String(change.entity_id)] = {
                ...existing,
                status: 'revoked',
                revoked_at: change.occurred_at,
                updated_at: change.occurred_at,
              }
            }
          }
        }
        const active = await fetchAllNotifications(token, 'active')
        for (const item of active) {
          map[String(item.id)] = item
        }
        notifications.value = map
        nextCursor = Math.max(changes.nextCursor, state.cursor, syncCursor.value)
      }

      syncCursor.value = nextCursor
      lastSyncAt.value = new Date().toISOString()
      syncError.value = null
      online.value = true
      try {
        await api.ackSyncCursor(token, nextCursor)
      } catch (error) {
        markNetworkFailure(error)
        if (error instanceof ApiError && error.status === 401) {
          await handleCredentialRevoked()
          return
        }
      }
      await saveCache()
      reportDeliveredForCurrent()
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && mode !== 'full') {
        retryFull = true
      } else if (error instanceof ApiError && error.status === 401) {
        await handleCredentialRevoked()
      } else {
        markNetworkFailure(error)
        syncError.value =
          error instanceof TypeError
            ? '无法连接服务器，继续展示本地缓存'
            : errorMessage(error, '同步失败，已保留本地缓存')
      }
    } finally {
      syncInFlight = false
      syncing.value = false
      if (retryFull) {
        void syncNow('full')
      } else if (syncAgain) {
        syncAgain = false
        void syncNow('incremental')
      }
    }
  }

  async function retrySync(): Promise<void> {
    syncError.value = null
    await syncNow('full')
  }

  async function handleCredentialRevoked(): Promise<void> {
    if (phase.value === 'unpaired') {
      return
    }
    stopActive()
    stopEnrollmentPolling()
    classId.value = null
    devicePublicId.value = null
    notifications.value = {}
    enrollment.value = null
    qrDataUrl.value = null
    phase.value = 'unpaired'
    pairingError.value = '设备凭证已失效，请联系管理员重新配对'
    const record: DeviceCredentialRecord = {
      installationId: credential.value?.installationId ?? newInstallationId(),
    }
    credential.value = record
    try {
      await saveCredentialRecord(record)
    } catch (error) {
      console.warn('清理失效设备凭证失败', error)
      await clearCredentialRecord().catch(() => undefined)
    }
  }

  function clearWsAuthTimer(): void {
    if (wsAuthTimer !== null) {
      window.clearTimeout(wsAuthTimer)
      wsAuthTimer = null
    }
  }

  function closeRealtime(): void {
    if (wsReconnectTimer !== null) {
      window.clearTimeout(wsReconnectTimer)
      wsReconnectTimer = null
    }
    clearWsAuthTimer()
    const socket = ws
    ws = null
    wsAuthenticated = false
    realtime.value = false
    if (socket) {
      socket.onclose = null
      socket.onerror = null
      socket.onmessage = null
      socket.onopen = null
      try {
        socket.close()
      } catch {
        // socket already closed
      }
    }
  }

  function scheduleReconnect(): void {
    if (stopped || phase.value !== 'active' || wsReconnectTimer !== null) {
      return
    }
    const delay = reconnectDelaySeconds(wsReconnectAttempt)
    wsReconnectAttempt += 1
    wsReconnectTimer = window.setTimeout(() => {
      wsReconnectTimer = null
      connectRealtime()
    }, delay * 1000)
  }

  async function connectRealtime(): Promise<void> {
    if (stopped || phase.value !== 'active' || ws || wsConnecting) {
      return
    }
    const token = currentToken()
    if (!token) {
      return
    }
    wsConnecting = true
    try {
      const ticket = await api.getWsTicket(token)
      if (stopped || phase.value !== 'active' || ws) {
        return
      }
      const socket = new WebSocket(ticket.ws_url)
      ws = socket
      socket.onopen = () => {
        socket.send(
          JSON.stringify({
            type: 'auth',
            ticket: ticket.ticket,
            client: 'classroom',
            client_version: APP_VERSION,
          }),
        )
        clearWsAuthTimer()
        wsAuthTimer = window.setTimeout(() => {
          if (ws === socket && !wsAuthenticated) {
            try {
              socket.close()
            } catch {
              // ignore
            }
          }
        }, 10_000)
      }
      socket.onmessage = (event) => {
        handleWsMessage(event.data)
      }
      socket.onerror = () => {
        try {
          socket.close()
        } catch {
          // ignore
        }
      }
      socket.onclose = () => {
        clearWsAuthTimer()
        if (ws === socket) {
          ws = null
          wsAuthenticated = false
          realtime.value = false
          scheduleReconnect()
        }
      }
    } catch (error) {
      markNetworkFailure(error)
      if (error instanceof ApiError && error.status === 401) {
        await handleCredentialRevoked()
        return
      }
      scheduleReconnect()
    } finally {
      wsConnecting = false
    }
  }

  function handleWsMessage(raw: unknown): void {
    if (typeof raw !== 'string') {
      return
    }
    let message: {
      type?: string
      event?: { event_type?: string; cursor?: number | null }
    }
    try {
      message = JSON.parse(raw) as typeof message
    } catch {
      return
    }
    if (message.type === 'auth.ok') {
      clearWsAuthTimer()
      wsAuthenticated = true
      realtime.value = true
      wsReconnectAttempt = 0
      markOnline()
      requestSync()
      return
    }
    if (message.type === 'heartbeat.ack') {
      markOnline()
      return
    }
    if (message.type === 'event') {
      const eventType = message.event?.event_type ?? ''
      if (eventType.startsWith('notification.') || eventType === 'sync.required') {
        requestSync()
      }
      return
    }
    if (message.type === 'error') {
      try {
        ws?.close()
      } catch {
        // ignore
      }
    }
  }

  function eventKey(type: 'delivered' | 'displayed', notification: Notification): string {
    return `cls:${devicePublicId.value ?? 'device'}:${type}:${notification.id}:v${notification.version}`
  }

  async function reportEventIfNeeded(
    notification: Notification,
    type: 'delivered' | 'displayed',
  ): Promise<void> {
    const token = currentToken()
    if (!token || !online.value) {
      return
    }
    const key = eventKey(type, notification)
    if (reportedEvents.value.has(key)) {
      return
    }
    reportedEvents.value.add(key)
    try {
      await api.reportEvent(
        token,
        notification.id,
        {
          event_type: type,
          notification_version: notification.version,
          occurred_at: new Date().toISOString(),
        },
        key,
      )
      await saveCache()
    } catch (error) {
      if (error instanceof TypeError) {
        reportedEvents.value.delete(key)
        markNetworkFailure(error)
        return
      }
      if (error instanceof ApiError && error.status === 401) {
        await handleCredentialRevoked()
      }
      // 409/422 表示版本或状态已变化；保留幂等键，避免重复上报同一版本。
    }
  }

  function reportDeliveredForCurrent(): void {
    for (const notification of currentList.value) {
      void reportEventIfNeeded(notification, 'delivered')
    }
  }

  watch(
    () => mainNotification.value,
    (notification) => {
      if (displayedTimer !== null) {
        window.clearTimeout(displayedTimer)
        displayedTimer = null
      }
      if (!notification) {
        return
      }
      const id = notification.id
      const version = notification.version
      displayedTimer = window.setTimeout(() => {
        displayedTimer = null
        const current = mainNotification.value
        if (current && current.id === id && current.version === version) {
          void reportEventIfNeeded(current, 'displayed')
        }
      }, 1000)
    },
  )

  watch(
    () => currentList.value.map((item) => item.id).join(','),
    () => {
      const list = currentList.value
      if (!baselineReady) {
        if (phase.value === 'active' && cacheLoaded.value) {
          for (const item of list) {
            knownNotificationIds.add(item.id)
          }
          baselineReady = true
        }
        return
      }
      let shouldTone = false
      for (const item of list) {
        if (!knownNotificationIds.has(item.id)) {
          knownNotificationIds.add(item.id)
          if (item.priority === 'important') {
            shouldTone = true
          }
        }
      }
      if (shouldTone) {
        playImportantTone()
      }
    },
  )

  function maybeAutoOpenImages(): void {
    const notification = mainNotification.value
    if (!notification || viewerOpen.value || viewerLoading.value || !online.value) {
      return
    }
    const key = `${notification.id}:v${notification.version}`
    if (autoViewerAttempts.has(key)) {
      return
    }
    const images = notification.attachments.filter(
      (item) => item.status === 'ready' && isAttachmentImage(item.content_type),
    )
    if (images.length === 0) {
      return
    }
    autoViewerAttempts.add(key)
    void openImages(notification, true)
  }

  watch(() => mainNotification.value, maybeAutoOpenImages)

  watch(online, (isOnline) => {
    if (isOnline && phase.value === 'active') {
      reportDeliveredForCurrent()
      requestSync()
      maybeAutoOpenImages()
    }
  })

  async function openImages(notification: Notification, automatic: boolean): Promise<void> {
    if (viewerLoading.value) {
      return
    }
    if (automatic && (viewerOpen.value || !online.value)) {
      // 多条通知同时触发图片查看的排队策略仍为 PENDING（P07），
      // 因此不在已有查看器打开时强制切换；离线时也不主动发起下载。
      return
    }
    const token = currentToken()
    if (!token) {
      return
    }
    const images = notification.attachments.filter(
      (item) => item.status === 'ready' && isAttachmentImage(item.content_type),
    )
    if (images.length === 0) {
      mediaMessage.value = '该通知没有可显示的图片'
      return
    }
    if (viewerOpen.value) {
      closeViewer()
    }
    viewerLoading.value = true
    viewerError.value = null
    mediaMessage.value = null
    viewerTitle.value = notification.title
    viewerSourceId = notification.id
    viewerSourceVersion = notification.version
    viewerCloseWhenStale = isCurrent(notification, now.value)
    const loaded: ViewerImage[] = []
    const autoKey = `${notification.id}:v${notification.version}`
    for (const attachment of images) {
      try {
        const blob = await api.fetchAttachmentBlob(token, attachment.id)
        if (!blob.type.startsWith('image/')) {
          throw new Error('附件内容不是图片')
        }
        loaded.push({
          attachmentId: attachment.id,
          filename: attachment.original_filename,
          url: URL.createObjectURL(blob),
        })
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          await handleCredentialRevoked()
          viewerLoading.value = false
          return
        }
        if (automatic && error instanceof TypeError) {
          autoViewerAttempts.delete(autoKey)
          continue
        }
        viewerError.value = errorMessage(error, '部分图片加载失败')
      }
    }
    viewerLoading.value = false
    if (loaded.length === 0) {
      if (automatic) {
        if (viewerError.value && online.value) {
          mediaMessage.value = viewerError.value
        } else {
          autoViewerAttempts.delete(autoKey)
        }
        viewerError.value = null
        return
      }
      viewerImages.value = []
      viewerIndex.value = 0
      viewerOpen.value = true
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
    viewerSourceVersion = null
    viewerCloseWhenStale = false
  }

  watch(
    () => currentList.value.map((item) => `${item.id}:${item.version}`).join(','),
    () => {
      if (!viewerOpen.value || !viewerCloseWhenStale || viewerSourceId === null) {
        return
      }
      const source = notifications.value[String(viewerSourceId)]
      if (
        !source ||
        !isCurrent(source, now.value) ||
        source.version !== viewerSourceVersion
      ) {
        closeViewer()
      }
    },
  )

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

  function openHistoryImages(notification: Notification): void {
    void openImages(notification, false)
  }

  function handleBrowserOnline(): void {
    online.value = true
    if (phase.value === 'active') {
      requestSync()
      if (!ws) {
        connectRealtime()
      }
    }
  }

  function handleBrowserOffline(): void {
    online.value = false
  }

  window.addEventListener('online', handleBrowserOnline)
  window.addEventListener('offline', handleBrowserOffline)

  onBeforeUnmount(() => {
    stopActive()
    stopEnrollmentPolling()
    if (clockTimer !== null) {
      window.clearInterval(clockTimer)
      clockTimer = null
    }
    window.removeEventListener('online', handleBrowserOnline)
    window.removeEventListener('offline', handleBrowserOffline)
  })

  void initialize()

  return {
    phase,
    pairingError,
    syncError,
    serverUrl,
    packagedServerUrl,
    serverSettingsOpen,
    serverTestBusy,
    serverMessage,
    serverMessageKind,
    enrollment,
    qrDataUrl,
    enrollmentRemaining,
    classId,
    devicePublicId,
    currentList,
    mainNotification,
    secondaryNotifications,
    historyItems,
    hasCachedNotifications,
    cacheMode,
    cacheLabel,
    storageLabel,
    now,
    online,
    realtime,
    syncing,
    lastSyncAt,
    viewerOpen,
    viewerImages,
    viewerIndex,
    viewerTitle,
    viewerLoading,
    viewerError,
    mediaMessage,
    grantDialogOpen,
    grantCode,
    grantQrDataUrl,
    grantLoading,
    grantError,
    grantRemaining,
    viewerCanPrev,
    viewerCanNext,
    beginPairing,
    toggleServerSettings,
    testServerUrl,
    saveServerUrl,
    resetServerUrl,
    retrySync,
    openImages,
    openHistoryImages,
    closeViewer,
    previousImage,
    nextImage,
    openGrantDialog,
    closeGrantDialog,
    generateGrantCode,
  }
}
