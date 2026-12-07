import { normalizeServerUrl, PACKAGED_SERVER_URL } from './server-config'
import type {
  Acknowledgement,
  Attachment,
  ClassPage,
  CurrentUser,
  DeviceInfo,
  DevicePage,
  DeviceTeacherGrant,
  ForwardResult,
  LoginResponse,
  Notification,
  NotificationCategory,
  NotificationPage,
  NotificationPriority,
  NotificationRevisionPage,
  NotificationStatusSummary,
  SessionList,
  WsTicket,
} from './types'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null

  constructor(status: number, code: string, message: string, requestId: string | null = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  token?: string
  headers?: Record<string, string>
  json?: unknown
}

interface ErrorBody {
  code?: string
  message?: string
  request_id?: string
}

export interface NotificationCreateInput {
  class_id: number
  title: string
  body: string
  category: NotificationCategory
  priority: NotificationPriority
  valid_from?: string | null
  valid_until?: string | null
}

export interface NotificationUpdateInput {
  title?: string
  body?: string
  category?: NotificationCategory
  priority?: NotificationPriority
  change_summary?: string
}

export interface NotificationFilters {
  classId?: number | null
  status?: string | null
  priority?: string | null
  includeRevoked?: boolean
  cursor?: string | null
  limit?: number
}

async function parseError(response: Response): Promise<ApiError> {
  let payload: ErrorBody = {}
  try {
    payload = (await response.json()) as ErrorBody
  } catch {
    // Non-JSON proxy errors.
  }
  return new ApiError(
    response.status,
    payload.code ?? 'HTTP_ERROR',
    payload.message ?? `请求失败（HTTP ${response.status}）`,
    payload.request_id ?? null,
  )
}

export class TeacherApi {
  baseUrl: string

  constructor(baseUrl?: string) {
    this.baseUrl = normalizeServerUrl(baseUrl) ?? PACKAGED_SERVER_URL
  }

  setBaseUrl(value: string): void {
    this.baseUrl = normalizeServerUrl(value) ?? PACKAGED_SERVER_URL
  }

  private async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers: Record<string, string> = { ...options.headers }
    if (options.token) {
      headers.Authorization = `Bearer ${options.token}`
    }
    let body: BodyInit | undefined
    if (options.json !== undefined) {
      headers['Content-Type'] = 'application/json'
      body = JSON.stringify(options.json)
    }
    const response = await fetch(`${this.baseUrl}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body,
    })
    if (!response.ok) {
      throw await parseError(response)
    }
    if (response.status === 204) {
      return undefined as T
    }
    return (await response.json()) as T
  }

  login(username: string, password: string): Promise<LoginResponse> {
    return this.request<LoginResponse>('/api/v1/auth/login', {
      method: 'POST',
      json: { username, password, client_type: 'desktop_teacher' },
    })
  }

  logout(token: string): Promise<void> {
    return this.request<void>('/api/v1/auth/logout', { method: 'POST', token })
  }

  getMe(token: string): Promise<CurrentUser> {
    return this.request<CurrentUser>('/api/v1/auth/me', { token })
  }

  changePassword(token: string, currentPassword: string, newPassword: string): Promise<void> {
    return this.request<void>('/api/v1/auth/password', {
      method: 'PATCH',
      token,
      json: { current_password: currentPassword, new_password: newPassword },
    })
  }

  listSessions(token: string): Promise<SessionList> {
    return this.request<SessionList>('/api/v1/auth/sessions', { token })
  }

  revokeSession(token: string, sessionId: number): Promise<void> {
    return this.request<void>(`/api/v1/auth/sessions/${sessionId}`, {
      method: 'DELETE',
      token,
    })
  }

  listDevices(token: string, limit = 100): Promise<DevicePage> {
    const params = new URLSearchParams({ limit: String(limit) })
    return this.request<DevicePage>(`/api/v1/devices?${params.toString()}`, { token })
  }

  listClasses(token: string, cursor: string | null = null, limit = 100): Promise<ClassPage> {
    const params = new URLSearchParams({ limit: String(limit) })
    if (cursor) {
      params.set('cursor', cursor)
    }
    return this.request<ClassPage>(`/api/v1/classes?${params.toString()}`, { token })
  }

  listNotifications(token: string, filters: NotificationFilters = {}): Promise<NotificationPage> {
    const params = new URLSearchParams({ limit: String(filters.limit ?? 100) })
    if (filters.classId != null) {
      params.set('class_id', String(filters.classId))
    }
    if (filters.status) {
      params.set('status', filters.status)
    }
    if (filters.priority) {
      params.set('priority', filters.priority)
    }
    if (filters.includeRevoked) {
      params.set('include_revoked', 'true')
    }
    if (filters.cursor) {
      params.set('cursor', filters.cursor)
    }
    return this.request<NotificationPage>(`/api/v1/notifications?${params.toString()}`, { token })
  }

  getNotification(token: string, notificationId: number): Promise<Notification> {
    return this.request<Notification>(`/api/v1/notifications/${notificationId}`, { token })
  }

  createNotification(token: string, payload: NotificationCreateInput): Promise<Notification> {
    return this.request<Notification>('/api/v1/notifications', {
      method: 'POST',
      token,
      json: payload,
    })
  }

  updateNotification(
    token: string,
    notificationId: number,
    payload: NotificationUpdateInput,
  ): Promise<Notification> {
    return this.request<Notification>(`/api/v1/notifications/${notificationId}`, {
      method: 'PATCH',
      token,
      json: payload,
    })
  }

  publishNotification(
    token: string,
    notificationId: number,
    publishAt: string | null,
  ): Promise<Notification> {
    return this.request<Notification>(`/api/v1/notifications/${notificationId}/publish`, {
      method: 'POST',
      token,
      json: publishAt ? { publish_at: publishAt } : {},
    })
  }

  revokeNotification(
    token: string,
    notificationId: number,
    reason: string | null,
  ): Promise<Notification> {
    return this.request<Notification>(`/api/v1/notifications/${notificationId}/revoke`, {
      method: 'POST',
      token,
      json: reason ? { reason } : {},
    })
  }

  getNotificationHistory(
    token: string,
    notificationId: number,
  ): Promise<NotificationRevisionPage> {
    return this.request<NotificationRevisionPage>(
      `/api/v1/notifications/${notificationId}/history?limit=100`,
      { token },
    )
  }

  getNotificationStatus(token: string, notificationId: number): Promise<NotificationStatusSummary> {
    return this.request<NotificationStatusSummary>(
      `/api/v1/notifications/${notificationId}/status`,
      { token },
    )
  }

  acknowledge(
    token: string,
    notificationId: number,
    idempotencyKey: string,
  ): Promise<Acknowledgement> {
    return this.request<Acknowledgement>(
      `/api/v1/notifications/${notificationId}/acknowledge`,
      {
        method: 'POST',
        token,
        headers: { 'Idempotency-Key': idempotencyKey },
      },
    )
  }

  forward(
    token: string,
    notificationId: number,
    idempotencyKey: string,
    note: string | null,
  ): Promise<ForwardResult> {
    return this.request<ForwardResult>(`/api/v1/notifications/${notificationId}/forward`, {
      method: 'POST',
      token,
      headers: { 'Idempotency-Key': idempotencyKey },
      json: note ? { note } : {},
    })
  }

  async uploadAttachment(
    token: string,
    notificationId: number,
    notificationVersion: number,
    file: File,
  ): Promise<Attachment> {
    const form = new FormData()
    form.append('notification_id', String(notificationId))
    form.append('notification_version', String(notificationVersion))
    form.append('file', file)
    const response = await fetch(`${this.baseUrl}/api/v1/attachments`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    })
    if (!response.ok) {
      throw await parseError(response)
    }
    return (await response.json()) as Attachment
  }

  async fetchAttachmentBlob(token: string, attachmentId: number): Promise<Blob> {
    const response = await fetch(`${this.baseUrl}/api/v1/attachments/${attachmentId}/content`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!response.ok) {
      throw await parseError(response)
    }
    return response.blob()
  }

  getWsTicket(token: string): Promise<WsTicket> {
    return this.request<WsTicket>('/api/v1/auth/ws-ticket', {
      method: 'POST',
      token,
    })
  }

  bindDevice(
    token: string,
    enrollmentId: string,
    pairingCode: string,
    classId: number,
  ): Promise<DeviceInfo> {
    return this.request<DeviceInfo>(
      `/api/v1/device-enrollments/${encodeURIComponent(enrollmentId)}/bind`,
      {
        method: 'POST',
        token,
        json: { pairing_code: pairingCode, class_id: classId },
      },
    )
  }

  grantDeviceAccess(
    token: string,
    enrollmentId: string,
    pairingCode: string,
  ): Promise<DeviceTeacherGrant> {
    return this.request<DeviceTeacherGrant>(
      `/api/v1/device-enrollments/${encodeURIComponent(enrollmentId)}/grant-teacher`,
      {
        method: 'POST',
        token,
        json: { pairing_code: pairingCode },
      },
    )
  }
}

export const api = new TeacherApi(PACKAGED_SERVER_URL)
