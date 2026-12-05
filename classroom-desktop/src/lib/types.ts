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

export interface PageMeta {
  next_cursor: string | null
  has_more: boolean
}

export interface NotificationPage {
  items: Notification[]
  page: PageMeta
}

export interface Device {
  id: number
  public_id: string
  class_id: number | null
  status: 'unbound' | 'active' | 'revoked'
  label: string | null
  app_version: string | null
  last_seen_at: string | null
  created_at: string
}

export interface EnrollmentSession {
  enrollment_id: string
  qr_payload: string
  expires_at: string
  status: 'pending' | 'bound' | 'expired' | 'revoked'
  enrollment_secret: string
}

export interface EnrollmentStatus {
  enrollment_id: string
  status: 'pending' | 'bound' | 'expired' | 'revoked'
  device: Device | null
}

export interface WsTicket {
  ticket: string
  expires_at: string
  ws_url: string
}

export interface TeacherGrantCode {
  enrollment_id: string
  qr_payload: string
  expires_at: string
  status: 'pending' | 'bound' | 'expired' | 'revoked'
}

export interface SyncChange {
  cursor: number
  entity_type: string
  entity_id: number
  notification_version: number | null
  operation: 'upsert' | 'revoke' | 'event'
  occurred_at: string
}

export interface SyncChangesResponse {
  changes: SyncChange[]
  next_cursor: number
  has_more: boolean
}

export interface SyncState {
  class_id: number
  cursor: number
  last_sync_at: string | null
  server_time: string
  device_online: boolean
  heartbeat_interval_seconds: number
  offline_after_seconds: number
  missed_heartbeats_threshold: number
}

export interface EventReportPayload {
  event_type: 'delivered' | 'displayed'
  notification_version: number
  occurred_at: string
}

export interface WsEnvelope {
  type: 'event'
  event: {
    event_id: string
    event_type: string
    schema_version: number
    occurred_at: string
    cursor: number | null
    scope: { class_id: number; device_id?: string | null }
    payload: Record<string, unknown>
  }
}

export interface ClassroomCacheState {
  schemaVersion: 1
  classId: number | null
  notifications: Record<string, Notification>
  syncCursor: number
  lastSyncAt: string | null
  reportedEvents: string[]
  updatedAt: string
}

export interface DeviceCredentialRecord {
  installationId: string
  enrollmentId?: string
  enrollmentSecret?: string
  enrollmentQrPayload?: string
  enrollmentExpiresAt?: string
  classId?: number
  devicePublicId?: string
}
