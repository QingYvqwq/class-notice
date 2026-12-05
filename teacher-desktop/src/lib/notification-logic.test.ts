import { describe, expect, it } from 'vitest'

import {
  canEditNotification,
  canPublishNotification,
  canRevokeNotification,
  formatBytes,
  parseServerTimestamp,
  sortNotifications,
  toIsoUtcFromLocal,
  validateAttachmentFiles,
} from './notification-logic'
import type { Attachment, CurrentUser, Notification } from './types'

const USER: CurrentUser = {
  id: 7,
  username: 'teacher',
  display_name: '张老师',
  status: 'active',
  must_change_password: false,
  roles: [{ role_code: 'homeroom_teacher', scopes: [] }],
}

const ADMIN: CurrentUser = {
  ...USER,
  id: 1,
  roles: [{ role_code: 'system_admin', scopes: [] }],
}

function makeNotification(overrides: Partial<Notification> = {}): Notification {
  const timestamp = '2026-12-05T10:00:00Z'
  return {
    id: 1,
    class_id: 1,
    school_id: 1,
    grade_id: 1,
    title: '作业提醒',
    body: '明天交作业',
    category: 'homework',
    priority: 'normal',
    status: 'draft',
    version: 1,
    display_duration_seconds: 120,
    published_at: null,
    scheduled_for: null,
    revoked_at: null,
    valid_from: timestamp,
    valid_until: '2026-12-06T10:00:00Z',
    created_by: 7,
    created_at: timestamp,
    updated_at: timestamp,
    lock_version: 0,
    attachments: [],
    ...overrides,
  }
}

function existingAttachment(size: number): Attachment {
  return {
    id: 1,
    notification_id: 1,
    notification_version: 1,
    original_filename: 'a.png',
    content_type: 'image/png',
    size_bytes: size,
    sha256: 'a'.repeat(64),
    width: 1,
    height: 1,
    status: 'ready',
    created_at: '2026-12-05T10:00:00Z',
  }
}

describe('server timestamps', () => {
  it('treats an offset-less timestamp as UTC', () => {
    expect(parseServerTimestamp('2026-12-05T10:00:00')).toBe(
      Date.parse('2026-12-05T10:00:00Z'),
    )
  })

  it('keeps an explicit offset', () => {
    expect(parseServerTimestamp('2026-12-05T18:00:00+08:00')).toBe(
      Date.parse('2026-12-05T10:00:00Z'),
    )
  })

  it('converts a local datetime input to an ISO UTC string', () => {
    const iso = toIsoUtcFromLocal('2026-12-06T08:30')
    expect(iso).not.toBeNull()
    expect(iso?.endsWith('Z')).toBe(true)
    expect(Number.isFinite(Date.parse(iso ?? ''))).toBe(true)
  })

  it('rejects invalid local datetime input', () => {
    expect(toIsoUtcFromLocal('not-a-date')).toBeNull()
    expect(toIsoUtcFromLocal('')).toBeNull()
  })
})

describe('notification ordering and permissions', () => {
  it('sorts newest id first', () => {
    const items = [makeNotification({ id: 2 }), makeNotification({ id: 9 }), makeNotification({ id: 4 })]
    expect(sortNotifications(items).map((item) => item.id)).toEqual([9, 4, 2])
  })

  it('only the creator can edit a non-revoked notification', () => {
    expect(canEditNotification(USER, makeNotification())).toBe(true)
    expect(canEditNotification(USER, makeNotification({ created_by: 8 }))).toBe(false)
    expect(canEditNotification(USER, makeNotification({ status: 'revoked' }))).toBe(false)
  })

  it('only the creator can publish a draft', () => {
    expect(canPublishNotification(USER, makeNotification())).toBe(true)
    expect(canPublishNotification(USER, makeNotification({ status: 'published' }))).toBe(false)
    expect(canPublishNotification(USER, makeNotification({ created_by: 8 }))).toBe(false)
  })

  it('allows creators and scoped admins to revoke', () => {
    expect(canRevokeNotification(USER, makeNotification({ created_by: 8 }))).toBe(false)
    expect(canRevokeNotification(ADMIN, makeNotification({ created_by: 8 }))).toBe(true)
    expect(canRevokeNotification(USER, makeNotification({ status: 'revoked' }))).toBe(false)
  })
})

describe('attachment validation', () => {
  it('accepts supported images within limits', () => {
    const files = [
      { name: 'a.jpg', type: 'image/jpeg', size: 1024 } as File,
      { name: 'b.png', type: 'image/png', size: 2048 } as File,
    ]
    expect(validateAttachmentFiles(files, [])).toEqual([])
  })

  it('rejects unsupported types and files over 50 MB', () => {
    const files = [
      { name: 'a.gif', type: 'image/gif', size: 1024 } as File,
      { name: 'b.png', type: 'image/png', size: 51 * 1024 * 1024 } as File,
    ]
    const errors = validateAttachmentFiles(files, [])
    expect(errors.some((item) => item.includes('JPEG/PNG/WebP'))).toBe(true)
    expect(errors.some((item) => item.includes('50 MB'))).toBe(true)
  })

  it('enforces 9 files and 100 MB total', () => {
    const existing = Array.from({ length: 9 }, () => existingAttachment(1024))
    expect(validateAttachmentFiles([{ name: 'a.png', type: 'image/png', size: 10 } as File], existing)[0]).toContain(
      '最多 9 张',
    )
    const largeExisting = [existingAttachment(60 * 1024 * 1024)]
    const largeNew = [{ name: 'b.webp', type: 'image/webp', size: 50 * 1024 * 1024 } as File]
    expect(validateAttachmentFiles(largeNew, largeExisting)[0]).toContain('100 MB')
  })
})

describe('formatBytes', () => {
  it('formats bytes, KB, and MB', () => {
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(2048)).toBe('2.0 KB')
    expect(formatBytes(2 * 1024 * 1024)).toBe('2.0 MB')
  })
})
