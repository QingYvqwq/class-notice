import type {
  CurrentUser,
  DeviceStatus,
  NotificationCategory,
  NotificationPriority,
  NotificationStatus,
  RoleAssignment,
  Scope,
  UserStatus,
} from './types'

export const ROLE_LABELS: Record<string, string> = {
  system_admin: '系统管理员',
  school_admin: '学校管理员',
  grade_admin: '年级管理员',
  homeroom_teacher: '班主任',
  subject_teacher: '任课教师',
}

export const ASSIGNABLE_ROLES = ['school_admin', 'grade_admin', 'homeroom_teacher', 'subject_teacher'] as const
export type AssignableRole = (typeof ASSIGNABLE_ROLES)[number]

export const ROLE_DESCRIPTIONS: Record<AssignableRole, string> = {
  school_admin: '管理指定学校的班级与教师',
  grade_admin: '管理指定年级的班级与教师',
  homeroom_teacher: '负责指定班级，可绑定教室设备',
  subject_teacher: '在指定班级发布通知',
}

export const USER_STATUS_LABELS: Record<UserStatus, string> = {
  active: '正常',
  disabled: '已停用',
}

export const DEVICE_STATUS_LABELS: Record<DeviceStatus, string> = {
  unbound: '未绑定',
  active: '已绑定',
  revoked: '已撤销',
}

export const NOTIFICATION_STATUS_LABELS: Record<NotificationStatus, string> = {
  draft: '草稿',
  published: '已发布',
  delivered: '已送达',
  confirmed: '已确认',
  revoked: '已撤销',
  undeliverable: '无法送达',
}

export const NOTIFICATION_PRIORITY_LABELS: Record<NotificationPriority, string> = {
  normal: '普通',
  important: '重要',
  urgent: '紧急',
}

export const NOTIFICATION_CATEGORY_LABELS: Record<NotificationCategory, string> = {
  homework: '作业',
  teaching: '教学',
  exam: '考试',
  temporary: '临时',
  school: '学校',
  other: '其他',
}

export function roleLabel(code: string): string {
  return ROLE_LABELS[code] ?? code
}

export function hasRole(user: CurrentUser | null, roleCode: string): boolean {
  return Boolean(user?.roles.some((role) => role.role_code === roleCode))
}

export function isSystemAdmin(user: CurrentUser | null): boolean {
  return hasRole(user, 'system_admin')
}

// MySQL DATETIME values are stored in UTC but serialized without an offset.
// Treat offset-less timestamps as UTC so they render in the browser's timezone.
function parseServerDate(value: string): Date {
  const hasOffset = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value)
  return new Date(hasOffset ? value : `${value}Z`)
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = parseServerDate(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function formatScope(scope: Scope, classNameById?: Map<number, string>): string {
  switch (scope.scope_type) {
    case 'global':
      return '全局'
    case 'school':
      return `学校 #${scope.school_id ?? '?'}`
    case 'grade':
      return `年级 #${scope.grade_id ?? '?'}（学校 #${scope.school_id ?? '?'}）`
    case 'class': {
      const name = scope.class_id != null ? classNameById?.get(scope.class_id) : undefined
      return name ? `班级「${name}」` : `班级 #${scope.class_id ?? '?'}`
    }
    default:
      return scope.scope_type
  }
}

export function formatRoleAssignment(
  assignment: RoleAssignment,
  classNameById?: Map<number, string>,
): string {
  const label = roleLabel(assignment.role_code)
  if (assignment.scopes.length === 0) return label
  const scopes = assignment.scopes.map((scope) => formatScope(scope, classNameById)).join('、')
  return `${label}（${scopes}）`
}

export function rolesSummary(
  roles: RoleAssignment[],
  classNameById?: Map<number, string>,
): string {
  if (roles.length === 0) return '未分配角色'
  return roles.map((role) => formatRoleAssignment(role, classNameById)).join('；')
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message
  return String(error)
}
