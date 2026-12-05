import type {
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

/**
 * 契约规定服务端时间为 UTC。部分数据库驱动序列化时不带时区后缀，
 * 此时按 UTC 解析，避免浏览器把它误当作本地时间。
 */
export function parseServerTimestamp(value: string | null | undefined): number | null {
  if (!value) {
    return null
  }
  const normalized = /(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`
  const parsed = Date.parse(normalized)
  return Number.isFinite(parsed) ? parsed : null
}

function parseTime(value: string | null | undefined): number | null {
  return parseServerTimestamp(value)
}

export function isTerminal(notification: Notification): boolean {
  return (
    notification.status === 'revoked' ||
    notification.status === 'undeliverable' ||
    notification.status === 'draft'
  )
}

/**
 * 当前仍应展示的通知。紧急通知只能由确认或撤销结束；
 * 普通/重要通知在业务有效期结束后不再作为当前通知。
 */
export function isCurrent(notification: Notification, nowMs: number): boolean {
  if (isTerminal(notification)) {
    return false
  }
  if (notification.priority === 'urgent') {
    return notification.status !== 'confirmed'
  }
  const validUntil = parseTime(notification.valid_until)
  return validUntil === null || validUntil > nowMs
}

/**
 * 可进入主展示区的通知：紧急通知持续到确认/撤销；
 * 普通/重要通知只在各自的展示时长内占用主展示区。
 */
export function isMainEligible(notification: Notification, nowMs: number): boolean {
  if (!isCurrent(notification, nowMs)) {
    return false
  }
  if (notification.priority === 'urgent') {
    return true
  }
  const published = parseTime(notification.published_at ?? notification.created_at)
  if (published === null) {
    return true
  }
  const durationMs = Math.max(0, notification.display_duration_seconds) * 1000
  return nowMs - published < durationMs
}

export function sortForDisplay(items: Notification[]): Notification[] {
  return [...items].sort((left, right) => {
    const priorityDiff = PRIORITY_ORDER[left.priority] - PRIORITY_ORDER[right.priority]
    if (priorityDiff !== 0) {
      return priorityDiff
    }
    const leftTime = parseTime(left.published_at ?? left.created_at) ?? 0
    const rightTime = parseTime(right.published_at ?? right.created_at) ?? 0
    if (leftTime !== rightTime) {
      return rightTime - leftTime
    }
    return right.id - left.id
  })
}

export function currentNotifications(items: Notification[], nowMs: number): Notification[] {
  return sortForDisplay(items.filter((item) => isCurrent(item, nowMs)))
}

export function selectMainNotification(
  items: Notification[],
  nowMs: number,
): Notification | null {
  const eligible = sortForDisplay(items.filter((item) => isMainEligible(item, nowMs)))
  return eligible[0] ?? null
}

export function sortHistory(items: Notification[]): Notification[] {
  return [...items]
    .filter((item) => item.status !== 'draft')
    .sort((left, right) => {
      const leftTime = parseTime(left.updated_at) ?? parseTime(left.created_at) ?? 0
      const rightTime = parseTime(right.updated_at) ?? parseTime(right.created_at) ?? 0
      if (leftTime !== rightTime) {
        return rightTime - leftTime
      }
      return right.id - left.id
    })
}

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

export function formatDateTime(value: string | null): string {
  const parsed = parseTime(value)
  if (parsed === null) {
    return '—'
  }
  const date = new Date(parsed)
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(
    date.getMinutes(),
  )}`
}

export function formatClock(value: number): string {
  const date = new Date(value)
  return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

export function formatDateTimeFull(value: number): string {
  const date = new Date(value)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

export function formatRemaining(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds))
  const minutes = Math.floor(safe / 60)
  const rest = safe % 60
  if (minutes <= 0) {
    return `${rest} 秒`
  }
  return `${minutes} 分 ${pad(rest)} 秒`
}

export function formatRelativeSync(value: string | null, nowMs: number): string {
  const parsed = parseTime(value)
  if (parsed === null) {
    return '尚未同步'
  }
  const seconds = Math.max(0, Math.floor((nowMs - parsed) / 1000))
  if (seconds < 10) {
    return '刚刚同步'
  }
  if (seconds < 60) {
    return `${seconds} 秒前同步`
  }
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) {
    return `${minutes} 分钟前同步`
  }
  const hours = Math.floor(minutes / 60)
  return `${hours} 小时前同步`
}

export function isAttachmentImage(contentType: string): boolean {
  return contentType.startsWith('image/')
}
