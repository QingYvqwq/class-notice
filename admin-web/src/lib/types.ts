export type UserStatus = 'active' | 'disabled'
export type ScopeType = 'global' | 'school' | 'grade' | 'class'

export interface Scope {
  scope_type: ScopeType
  school_id: number | null
  grade_id: number | null
  class_id: number | null
}

export interface RoleAssignment {
  role_code: string
  scopes: Scope[]
}

export interface SessionInfo {
  id: number
  client_type: 'web_admin' | 'desktop_teacher'
  created_at: string
  last_seen_at: string | null
  expires_at: string | null
  current: boolean
}

export interface CurrentUser {
  id: number
  username: string
  display_name: string
  status: UserStatus
  must_change_password: boolean
  roles: RoleAssignment[]
}

export interface LoginResponse {
  user: CurrentUser
  session: SessionInfo
  access_token: string | null
  csrf_token: string | null
}

export interface PageMeta {
  next_cursor: string | null
  has_more: boolean
}

export interface Teacher {
  id: number
  username: string
  display_name: string
  status: UserStatus
  must_change_password: boolean
  roles: RoleAssignment[]
  temporary_password: string | null
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export interface TeacherPage {
  items: Teacher[]
  page: PageMeta
}

export interface PasswordResetResponse {
  user_id: number
  temporary_password: string
  must_change_password: boolean
}

export interface Classroom {
  id: number
  school_id: number
  grade_id: number
  homeroom_teacher_id: number | null
  name: string
  status: UserStatus
}

export interface ClassPage {
  items: Classroom[]
  page: PageMeta
}

export interface GradeOption {
  id: number
  school_id: number
  name: string
  status: UserStatus
}

export interface SchoolOption {
  id: number
  code: string
  name: string
  status: UserStatus
  grades: GradeOption[]
}

export interface Organization {
  schools: SchoolOption[]
}

export type DeviceStatus = 'unbound' | 'active' | 'revoked'

export interface Device {
  id: number
  public_id: string
  class_id: number | null
  status: DeviceStatus
  is_online: boolean
  label: string | null
  app_version: string | null
  last_seen_at: string | null
  created_at: string
}

export interface DevicePage {
  items: Device[]
  page: PageMeta
}

export interface DeviceEnrollmentSession {
  enrollment_id: string
  qr_payload: string
  expires_at: string
  status: 'pending' | 'bound' | 'expired' | 'revoked'
  enrollment_secret: string
}

export type NotificationCategory = 'homework' | 'teaching' | 'exam' | 'temporary' | 'school' | 'other'
export type NotificationPriority = 'normal' | 'important' | 'urgent'
export type NotificationStatus =
  | 'draft'
  | 'published'
  | 'delivered'
  | 'confirmed'
  | 'revoked'
  | 'undeliverable'

export interface Attachment {
  id: number
  notification_id: number
  notification_version: number
  original_filename: string
  content_type: string
  size_bytes: number
  sha256: string
  width: number | null
  height: number | null
  status: 'ready' | 'rejected' | 'missing'
  created_at: string
}

export interface Notification {
  id: number
  class_id: number
  school_id: number
  grade_id: number
  title: string
  body: string
  category: NotificationCategory
  priority: NotificationPriority
  status: NotificationStatus
  version: number
  display_duration_seconds: number
  published_at: string | null
  scheduled_for: string | null
  revoked_at: string | null
  valid_from: string
  valid_until: string
  created_by: number
  created_at: string
  updated_at: string
  lock_version: number
  attachments: Attachment[]
}

export interface NotificationPage {
  items: Notification[]
  page: PageMeta
}

export interface AuditLog {
  id: number
  actor_type: string
  actor_id: number | null
  action: string
  target_type: string
  target_id: number | null
  result: string
  created_at: string
}

export interface AuditLogPage {
  items: AuditLog[]
  page: PageMeta
}

export interface HealthStatus {
  status: 'ok' | 'degraded' | 'error'
  checks: Record<string, string>
  version?: string
  time?: string
}

export interface ListParams {
  cursor?: string | null
  limit?: number
}
