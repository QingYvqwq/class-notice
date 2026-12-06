import type {
  EnrollmentSession,
  EnrollmentStatus,
  EventReportPayload,
  NotificationPage,
  SyncChangesResponse,
  SyncState,
  TeacherGrantCode,
  WsTicket,
} from './types'

const DEFAULT_BASE_URL = 'https://113.207.105.205:51443'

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

function normalizeBaseUrl(value: string | undefined): string {
  const base = (value ?? DEFAULT_BASE_URL).trim()
  return base.endsWith('/') ? base.slice(0, -1) : base
}

export class ClassroomApi {
  readonly baseUrl: string

  constructor(baseUrl?: string) {
    this.baseUrl = normalizeBaseUrl(baseUrl)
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
      let payload: ErrorBody = {}
      try {
        payload = (await response.json()) as ErrorBody
      } catch {
        // The server may return a non-JSON error (e.g. a proxy failure).
      }
      throw new ApiError(
        response.status,
        payload.code ?? 'HTTP_ERROR',
        payload.message ?? `请求失败（HTTP ${response.status}）`,
        payload.request_id ?? null,
      )
    }
    if (response.status === 204) {
      return undefined as T
    }
    return (await response.json()) as T
  }

  createEnrollment(installationId: string, appVersion: string): Promise<EnrollmentSession> {
    return this.request<EnrollmentSession>('/api/v1/device-enrollments', {
      method: 'POST',
      json: { installation_id: installationId, app_version: appVersion },
    })
  }

  getEnrollmentStatus(enrollmentId: string, enrollmentSecret: string): Promise<EnrollmentStatus> {
    return this.request<EnrollmentStatus>(
      `/api/v1/device-enrollments/${encodeURIComponent(enrollmentId)}`,
      { headers: { 'X-Enrollment-Secret': enrollmentSecret } },
    )
  }

  heartbeat(token: string): Promise<void> {
    return this.request<void>('/api/v1/device/heartbeat', {
      method: 'POST',
      token,
    })
  }

  getWsTicket(token: string): Promise<WsTicket> {
    return this.request<WsTicket>('/api/v1/device/ws-ticket', {
      method: 'POST',
      token,
    })
  }

  createTeacherGrantCode(token: string): Promise<TeacherGrantCode> {
    return this.request<TeacherGrantCode>('/api/v1/device/teacher-grant-codes', {
      method: 'POST',
      token,
    })
  }

  getActiveNotifications(token: string, cursor: string | null, limit = 200): Promise<NotificationPage> {
    const params = new URLSearchParams({ limit: String(limit) })
    if (cursor) {
      params.set('cursor', cursor)
    }
    return this.request<NotificationPage>(`/api/v1/sync/active?${params.toString()}`, { token })
  }

  getNotificationHistory(token: string, cursor: string | null, limit = 200): Promise<NotificationPage> {
    const params = new URLSearchParams({ limit: String(limit) })
    if (cursor) {
      params.set('cursor', cursor)
    }
    return this.request<NotificationPage>(`/api/v1/sync/history?${params.toString()}`, { token })
  }

  getChanges(token: string, sinceCursor: number, limit = 200): Promise<SyncChangesResponse> {
    const params = new URLSearchParams({
      since_cursor: String(sinceCursor),
      limit: String(limit),
    })
    return this.request<SyncChangesResponse>(`/api/v1/sync/changes?${params.toString()}`, { token })
  }

  ackSyncCursor(token: string, cursor: number): Promise<void> {
    return this.request<void>('/api/v1/sync/ack', {
      method: 'POST',
      token,
      json: { cursor },
    })
  }

  getSyncState(token: string): Promise<SyncState> {
    return this.request<SyncState>('/api/v1/sync/state', { token })
  }

  reportEvent(
    token: string,
    notificationId: number,
    payload: EventReportPayload,
    idempotencyKey: string,
  ): Promise<void> {
    return this.request<void>(`/api/v1/notifications/${notificationId}/events`, {
      method: 'POST',
      token,
      headers: { 'Idempotency-Key': idempotencyKey },
      json: payload,
    })
  }

  async fetchAttachmentBlob(token: string, attachmentId: number): Promise<Blob> {
    const response = await fetch(
      `${this.baseUrl}/api/v1/device/attachments/${attachmentId}/content`,
      { headers: { Authorization: `Bearer ${token}` } },
    )
    if (!response.ok) {
      let code = 'HTTP_ERROR'
      let message = `图片下载失败（HTTP ${response.status}）`
      try {
        const payload = (await response.json()) as ErrorBody
        code = payload.code ?? code
        message = payload.message ?? message
      } catch {
        // ignore non-JSON error body
      }
      throw new ApiError(response.status, code, message)
    }
    return response.blob()
  }
}

export const api = new ClassroomApi(import.meta.env.VITE_API_BASE_URL)
