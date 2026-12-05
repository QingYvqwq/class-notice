import type {
  Attachment,
  CurrentUser,
  Notification,
  NotificationCategory,
  NotificationPriority,
  NotificationStatus,
} from './types'

export const PRIORITY_LABEL: Record<NotificationPriority, string> = {
  normal: '普通',
  important: '重要',
  urgent: '紧急',
}

export const PRIORITY_ORDER: Record<NotificationPriority, number> = {
  urgent: 0,
  important: 1,
  normal: 2,
}

export const CATEGORY_LABEL: Record<NotificationCategory, string> = {
  homework: '作业',
  teaching: '教学',
  exam: '考试',
  temporary: '临时',
  school: '学校',
  other: '其他',
}

export const STATUS_LABEL: Record<NotificationStatus, string> = {
  draft: '草稿',
  published: '已发布',
  delivered: '已送达',
  confirmed: '已确认',
  revoked: '已撤销',
  undeliverable: '无法送达',
}

export const ROLE_LABEL: Record<string, string> = {
  system_admin: '系统管理员',
  school_admin: '学校管理员',
  grade_admin: '年级管理员',
  homeroom_teacher: '班主任',
  subject_teacher: '任课教师',
}

const MAX_ATTACHMENTS = 9
const MAX_FILE_BYTES = 50 * 1024 * 1024
const MAX_TOTAL_BYTES = 100 * 1024 * 1024
const ALLOWED_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp'])

export function parseServerTimestamp(value: string | null | undefined): number | null {
  if (!value) {
    return null
  }
  const normalized = /(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`
  const parsed = Date.parse(normalized)
  return Number.isFinite(parsed) ? parsed : null
}

export function toIsoUtcFromLocal(value: string): string | null {
  if (!value) {
    return null
  }
  const parsed = new Date(value)
  if (!Number.isFinite(parsed.getTime())) {
    return null
  }
  return parsed.toISOString()
}

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

export function formatDateTime(value: string | null): string {
  const parsed = parseServerTimestamp(value)
  if (parsed === null) {
    return '—'
  }
  const date = new Date(parsed)
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(
    date.getMinutes(),
  )}`
}

export function formatDateTimeFull(value: string | null): string {
  const parsed = parseServerTimestamp(value)
  if (parsed === null) {
    return '—'
  }
  const date = new Date(parsed)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

export function formatRelative(value: string | null, nowMs: number): string {
  const parsed = parseServerTimestamp(value)
  if (parsed === null) {
    return '—'
  }
  const seconds = Math.max(0, Math.floor((nowMs - parsed) / 1000))
  if (seconds < 10) {
    return '刚刚'
  }
  if (seconds < 60) {
    return `${seconds} 秒前`
  }
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) {
    return `${minutes} 分钟前`
  }
  const hours = Math.floor(minutes / 60)
  if (hours < 24) {
    return `${hours} 小时前`
  }
  return `${Math.floor(hours / 24)} 天前`
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function sortNotifications(items: Notification[]): Notification[] {
  return [...items].sort((left, right) => right.id - left.id)
}

export function sortByPriority(items: Notification[]): Notification[] {
  return [...items].sort((left, right) => {
    const priorityDiff = PRIORITY_ORDER[left.priority] - PRIORITY_ORDER[right.priority]
    if (priorityDiff !== 0) {
      return priorityDiff
    }
    return right.id - left.id
  })
}

export function canEditNotification(user: CurrentUser, notification: Notification): boolean {
  return notification.created_by === user.id && notification.status !== 'revoked'
}

export function canPublishNotification(user: CurrentUser, notification: Notification): boolean {
  return notification.created_by === user.id && notification.status === 'draft'
}

export function canRevokeNotification(user: CurrentUser, notification: Notification): boolean {
  if (notification.status === 'revoked') {
    return false
  }
  if (notification.created_by === user.id) {
    return true
  }
  const roles = new Set(user.roles.map((item) => item.role_code))
  return (
    roles.has('system_admin') ||
    roles.has('school_admin') ||
    roles.has('grade_admin')
  )
}

export function validateAttachmentFiles(
  files: File[],
  existing: Attachment[],
): string[] {
  const errors: string[] = []
  const ready = existing.filter((item) => item.status === 'ready')
  if (ready.length + files.length > MAX_ATTACHMENTS) {
    errors.push(`每条通知最多 ${MAX_ATTACHMENTS} 张图片，当前已有 ${ready.length} 张`)
  }
  let total = ready.reduce((sum, item) => sum + item.size_bytes, 0)
  for (const file of files) {
    if (!ALLOWED_TYPES.has(file.type)) {
      errors.push(`${file.name} 不是支持的图片格式（JPEG/PNG/WebP）`)
      continue
    }
    if (file.size > MAX_FILE_BYTES) {
      errors.push(`${file.name} 超过 50 MB`)
      continue
    }
    total += file.size
  }
  if (total > MAX_TOTAL_BYTES) {
    errors.push('图片总大小超过 100 MB')
  }
  return errors
}

export function isImageAttachment(attachment: Attachment): boolean {
  return attachment.status === 'ready' && attachment.content_type.startsWith('image/')
}

export function activityLabel(eventType: string): string {
  const labels: Record<string, string> = {
    'notification.published': '通知已发布',
    'notification.updated': '通知已更新',
    'notification.revoked': '通知已撤销',
    'notification.delivered': '设备已送达',
    'notification.displayed': '设备已展示',
    'notification.acknowledged': '教师已确认',
    'notification.forwarded': '教师已转告',
    'notification.undeliverable': '通知无法送达',
  }
  return labels[eventType] ?? eventType
}

export function errorMessage(error: unknown, fallback: string): string {
  if (error && typeof error === 'object' && 'message' in error) {
    const message = (error as { message?: unknown }).message
    if (typeof message === 'string' && message) {
      return message
    }
  }
  if (error instanceof TypeError) {
    return '无法连接服务器，请检查网络和 API 地址'
  }
  return fallback
}
