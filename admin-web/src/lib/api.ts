import type {
  AuditLogPage,
  ClassPage,
  Classroom,
  CurrentUser,
  Device,
  DeviceEnrollmentSession,
  DevicePage,
  HealthStatus,
  LoginResponse,
  Notification,
  NotificationPage,
  Organization,
  PasswordResetResponse,
  Scope,
  Teacher,
  TeacherPage,
} from './types'

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''
const CSRF_COOKIE = 'cn_csrf'

let csrfFallback: string | null = null

export class ApiError extends Error {
  status: number
  code: string
  requestId: string | null
  details: Record<string, unknown>

  constructor(
    message: string,
    options: {
      status: number
      code?: string
      requestId?: string | null
      details?: Record<string, unknown>
    },
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = options.status
    this.code = options.code ?? 'HTTP_ERROR'
    this.requestId = options.requestId ?? null
    this.details = options.details ?? {}
  }
}

function readCookie(name: string): string | null {
  const prefix = `${name}=`
  for (const part of document.cookie.split(';')) {
    const entry = part.trim()
    if (entry.startsWith(prefix)) {
      return decodeURIComponent(entry.slice(prefix.length))
    }
  }
  return null
}

export function currentCsrfToken(): string | null {
  return readCookie(CSRF_COOKIE) ?? csrfFallback
}

export function clearCsrfFallback(): void {
  csrfFallback = null
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  silent401?: boolean
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = options.method ?? 'GET'
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }
  if (method !== 'GET') {
    const token = currentCsrfToken()
    if (token) headers['X-CSRF-Token'] = token
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      credentials: 'include',
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    })
  } catch (error) {
    throw new ApiError('无法连接服务端，请检查网络或稍后重试', {
      status: 0,
      code: 'NETWORK_ERROR',
      details: { cause: error instanceof Error ? error.message : String(error) },
    })
  }

  if (!response.ok) {
    let message = `请求失败（HTTP ${response.status}）`
    let code = 'HTTP_ERROR'
    let requestId: string | null = null
    let details: Record<string, unknown> = {}
    try {
      const payload = (await response.json()) as {
        code?: string
        message?: string
        request_id?: string
        details?: Record<string, unknown>
      }
      if (payload.message) message = payload.message
      if (payload.code) code = payload.code
      if (payload.request_id) requestId = payload.request_id
      if (payload.details) details = payload.details
    } catch {
      // Non-JSON error body: keep the HTTP status message.
    }
    if (response.status === 401 && !options.silent401) {
      window.dispatchEvent(new CustomEvent('cn:unauthorized'))
    }
    throw new ApiError(message, {
      status: response.status,
      code,
      requestId,
      details,
    })
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

function toQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === '') continue
    search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export function getReadiness(): Promise<HealthStatus> {
  return request<HealthStatus>('/health/ready', { silent401: true })
}

export function login(username: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: { username, password, client_type: 'web_admin' },
    silent401: true,
  }).then((payload) => {
    if (payload.csrf_token) csrfFallback = payload.csrf_token
    return payload
  })
}

export function getCurrentUser(): Promise<CurrentUser> {
  return request<CurrentUser>('/api/v1/auth/me', { silent401: true })
}

export async function logout(): Promise<void> {
  try {
    await request<void>('/api/v1/auth/logout', { method: 'POST' })
  } finally {
    clearCsrfFallback()
  }
}

export function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  return request<void>('/api/v1/auth/password', {
    method: 'PATCH',
    body: { current_password: currentPassword, new_password: newPassword },
  })
}

export interface TeacherListParams {
  cursor?: string | null
  limit?: number
  q?: string
  status?: 'active' | 'disabled' | ''
}

export function listTeachers(params: TeacherListParams = {}): Promise<TeacherPage> {
  return request<TeacherPage>(
    `/api/v1/admin/users${toQuery({
      cursor: params.cursor,
      limit: params.limit ?? 20,
      q: params.q,
      status: params.status,
    })}`,
  )
}

export interface RoleAssignmentInput {
  role_code: string
  scopes: Scope[]
}

export function createTeacher(input: {
  username: string
  display_name: string
  initial_password?: string | null
  role_assignments: RoleAssignmentInput[]
}): Promise<Teacher> {
  return request<Teacher>('/api/v1/admin/users', {
    method: 'POST',
    body: {
      username: input.username,
      display_name: input.display_name,
      initial_password: input.initial_password || null,
      role_assignments: input.role_assignments,
    },
  })
}

export function updateTeacher(
  userId: number,
  input: { display_name?: string; status?: 'active' | 'disabled' },
): Promise<Teacher> {
  return request<Teacher>(`/api/v1/admin/users/${userId}`, {
    method: 'PATCH',
    body: input,
  })
}

export function replaceTeacherRoles(
  userId: number,
  assignments: RoleAssignmentInput[],
): Promise<Teacher> {
  return request<Teacher>(`/api/v1/admin/users/${userId}/roles`, {
    method: 'PUT',
    body: { assignments },
  })
}

export function resetTeacherPassword(userId: number): Promise<PasswordResetResponse> {
  return request<PasswordResetResponse>(`/api/v1/admin/users/${userId}/password-reset`, {
    method: 'POST',
  })
}

export function revokeTeacherSessions(userId: number): Promise<void> {
  return request<void>(`/api/v1/admin/users/${userId}/revoke-sessions`, {
    method: 'POST',
  })
}

export interface ClassListParams {
  cursor?: string | null
  limit?: number
}

export function listClasses(params: ClassListParams = {}): Promise<ClassPage> {
  return request<ClassPage>(
    `/api/v1/classes${toQuery({
      cursor: params.cursor,
      limit: params.limit ?? 100,
    })}`,
  )
}

export function assignHomeroom(classId: number, teacherId: number | null): Promise<Classroom> {
  return request<Classroom>(`/api/v1/admin/classes/${classId}`, {
    method: 'PATCH',
    body: { homeroom_teacher_id: teacherId },
  })
}

export function getOrganization(): Promise<Organization> {
  return request<Organization>('/api/v1/admin/classes/organization')
}

export function createClass(input: {
  name: string
  school_id: number
  grade_id: number
  homeroom_teacher_id: number | null
}): Promise<Classroom> {
  return request<Classroom>('/api/v1/admin/classes', {
    method: 'POST',
    body: input,
  })
}

export interface DeviceListParams {
  cursor?: string | null
  limit?: number
}

export function listDevices(params: DeviceListParams = {}): Promise<DevicePage> {
  return request<DevicePage>(
    `/api/v1/devices${toQuery({
      cursor: params.cursor,
      limit: params.limit ?? 100,
    })}`,
  )
}

export function revokeDevice(deviceId: number): Promise<Device> {
  return request<Device>(`/api/v1/devices/${deviceId}/revoke`, { method: 'POST' })
}

export function rePairDevice(deviceId: number): Promise<DeviceEnrollmentSession> {
  return request<DeviceEnrollmentSession>(`/api/v1/devices/${deviceId}/re-pair`, {
    method: 'POST',
  })
}

export interface NotificationListParams {
  cursor?: string | null
  limit?: number
  class_id?: number | null
  status?: string
  priority?: string
  include_revoked?: boolean
}

export function listNotifications(params: NotificationListParams = {}): Promise<NotificationPage> {
  return request<NotificationPage>(
    `/api/v1/notifications${toQuery({
      cursor: params.cursor,
      limit: params.limit ?? 50,
      class_id: params.class_id,
      status: params.status,
      priority: params.priority,
      include_revoked: params.include_revoked ?? true,
    })}`,
  )
}

export function revokeNotification(notificationId: number, reason?: string): Promise<Notification> {
  return request<Notification>(`/api/v1/notifications/${notificationId}/revoke`, {
    method: 'POST',
    body: { reason: reason || null },
  })
}

export interface AuditListParams {
  cursor?: string | null
  limit?: number
  action?: string
  actor_id?: number | null
}

export function listAuditLogs(params: AuditListParams = {}): Promise<AuditLogPage> {
  return request<AuditLogPage>(
    `/api/v1/admin/audit-logs${toQuery({
      cursor: params.cursor,
      limit: params.limit ?? 50,
      action: params.action,
      actor_id: params.actor_id,
    })}`,
  )
}

/** Load every teacher page (capped) for name maps and selector options. */
export async function listAllTeachers(): Promise<Teacher[]> {
  const items: Teacher[] = []
  let cursor: string | null = null
  for (let page = 0; page < 10; page += 1) {
    const result = await listTeachers({ cursor, limit: 100 })
    items.push(...result.items)
    if (!result.page.has_more || !result.page.next_cursor) break
    cursor = result.page.next_cursor
  }
  return items
}

export async function listAllClasses(): Promise<Classroom[]> {
  const items: Classroom[] = []
  let cursor: string | null = null
  for (let page = 0; page < 10; page += 1) {
    const result = await listClasses({ cursor, limit: 100 })
    items.push(...result.items)
    if (!result.page.has_more || !result.page.next_cursor) break
    cursor = result.page.next_cursor
  }
  return items
}
