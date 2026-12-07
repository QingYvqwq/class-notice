export type NotificationPriority = 'normal' | 'important' | 'urgent'

export type NotificationStatus =
  | 'draft'
  | 'published'
  | 'delivered'
  | 'confirmed'
  | 'revoked'
  | 'undeliverable'

export type NotificationCategory =
  | 'homework'
  | 'teaching'
  | 'exam'
  | 'temporary'
  | 'school'
  | 'other'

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

export interface CurrentUser {
  id: number
  username: string
  display_name: string
  status: UserStatus
  must_change_password: boolean
  roles: RoleAssignment[]
}

export interface SessionInfo {
  id: number
  client_type: 'web_admin' | 'desktop_teacher'
  created_at: string
  last_seen_at: string | null
  expires_at: string | null
  current: boolean
}

export interface LoginResponse {
  user: CurrentUser
  session: SessionInfo
  access_token: string | null
  csrf_token: string | null
}

export interface ClassInfo {
  id: number
  school_id: number
  grade_id: number
  homeroom_teacher_id: number | null
  name: string
  status: UserStatus
}

export interface PageMeta {
  next_cursor: string | null
  has_more: boolean
}

export interface ClassPage {
  items: ClassInfo[]
  page: PageMeta
}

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

export interface NotificationRevision {
  id: number
  notification_id: number
  version: number
  title: string
  body: string
  category: NotificationCategory
  priority: NotificationPriority
  created_by: number
  created_at: string
  change_summary: string | null
}

export interface NotificationRevisionPage {
  items: NotificationRevision[]
  page: PageMeta
}

export interface SessionList {
  items: SessionInfo[]
}

export interface WsTicket {
  ticket: string
  expires_at: string
  ws_url: string
}

export interface DeviceTeacherGrant {
  id: number
  device_id: number
  class_id: number
  teacher_user_id: number
  status: 'active' | 'revoked'
  capabilities: string[]
  granted_at: string | null
}

export interface DeviceInfo {
  id: number
  public_id: string
  class_id: number | null
  status: 'unbound' | 'active' | 'revoked'
  is_online: boolean
  label: string | null
  app_version: string | null
  last_seen_at: string | null
  created_at: string
}

export interface DevicePage {
  items: DeviceInfo[]
  page: PageMeta
}

export interface NotificationVersionStatus {
  version: number
  revision_created_at: string
  delivered_count: number
  displayed_count: number
  first_delivered_at: string | null
  last_delivered_at: string | null
  first_displayed_at: string | null
  last_displayed_at: string | null
  acknowledged_by: number | null
  acknowledged_by_name: string | null
  acknowledged_at: string | null
  forwarded_count: number
  first_forwarded_at: string | null
  last_forwarded_at: string | null
  forwarded_by: number | null
  forwarded_by_name: string | null
}

export interface NotificationStatusEvent {
  kind: 'delivered' | 'displayed' | 'acknowledged' | 'forwarded'
  notification_version: number
  occurred_at: string
  actor_id: number | null
  actor_name: string | null
  device_id: number | null
  device_name: string | null
}

export interface NotificationStatusSummary {
  notification_id: number
  current_version: number
  versions: NotificationVersionStatus[]
  timeline: NotificationStatusEvent[]
}

export interface Acknowledgement {
  notification_id: number
  notification_version: number
  teacher_id: number
  confirmed_at: string
}

export interface ForwardResult {
  notification_id: number
  notification_version: number
  teacher_id: number
  forwarded_at: string
}

export interface TeacherCredential {
  token: string
}

export interface TeacherEventPayload {
  notification_id?: number
  notification_version?: number
  [key: string]: unknown
}

export interface RealtimeEvent {
  event_id: string
  event_type: string
  schema_version: number
  occurred_at: string
  cursor: number | null
  scope: { class_id: number; device_id?: string | null }
  payload: TeacherEventPayload
}
