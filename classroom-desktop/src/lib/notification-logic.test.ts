import { describe, expect, it } from 'vitest'

import {
  currentNotifications,
  formatRemaining,
  isCurrent,
  isMainEligible,
  parseServerTimestamp,
  selectMainNotification,
  sortForDisplay,
} from './notification-logic'
import type { Notification } from './types'

const NOW = Date.parse('2026-12-05T10:00:30Z')

function makeNotification(overrides: Partial<Notification> = {}): Notification {
  const timestamp = '2026-12-05T10:00:00Z'
  return {
    id: 1,
    class_id: 7,
    school_id: 1,
    grade_id: 1,
    title: '交作业提醒',
    body: '明天上午交数学作业。',
    category: 'homework',
    priority: 'normal',
    status: 'published',
    version: 1,
    display_duration_seconds: 120,
    published_at: timestamp,
    scheduled_for: null,
    revoked_at: null,
    valid_from: timestamp,
    valid_until: '2026-12-06T10:00:00Z',
    created_by: 2,
    created_at: timestamp,
    updated_at: timestamp,
    lock_version: 1,
    attachments: [],
    ...overrides,
  }
}

describe('isCurrent', () => {
  it('keeps an urgent notification after display time and business validity', () => {
    const notification = makeNotification({
      priority: 'urgent',
      valid_until: '2026-12-04T10:00:00Z',
    })
    expect(isCurrent(notification, NOW)).toBe(true)
  })

  it('ends an urgent notification once acknowledged', () => {
    const notification = makeNotification({ priority: 'urgent', status: 'confirmed' })
    expect(isCurrent(notification, NOW)).toBe(false)
  })

  it('ends an urgent notification once revoked', () => {
    const notification = makeNotification({ priority: 'urgent', status: 'revoked' })
    expect(isCurrent(notification, NOW)).toBe(false)
  })

  it('keeps a normal notification inside its business validity window', () => {
    expect(isCurrent(makeNotification(), NOW)).toBe(true)
  })

  it('drops a normal notification after valid_until', () => {
    const notification = makeNotification({ valid_until: '2026-12-05T09:59:00Z' })
    expect(isCurrent(notification, NOW)).toBe(false)
  })
})

describe('main display selection', () => {
  it('removes normal notifications from the main area after their display duration', () => {
    const notification = makeNotification({ display_duration_seconds: 20 })
    expect(isCurrent(notification, NOW)).toBe(true)
    expect(isMainEligible(notification, NOW)).toBe(false)
  })

  it('keeps urgent notifications in the main area regardless of duration', () => {
    const notification = makeNotification({
      priority: 'urgent',
      display_duration_seconds: 20,
      published_at: '2026-12-05T08:00:00Z',
    })
    expect(isMainEligible(notification, NOW)).toBe(true)
  })
})

describe('sorting', () => {
  it('orders urgent before important before normal, then newest first', () => {
    const normal = makeNotification({ id: 1, priority: 'normal' })
    const urgentOld = makeNotification({
      id: 2,
      priority: 'urgent',
      published_at: '2026-12-05T09:00:00Z',
    })
    const urgentNew = makeNotification({
      id: 3,
      priority: 'urgent',
      published_at: '2026-12-05T09:30:00Z',
    })
    const important = makeNotification({ id: 4, priority: 'important' })

    expect(sortForDisplay([normal, urgentOld, important, urgentNew]).map((item) => item.id)).toEqual([
      3, 2, 4, 1,
    ])
  })

  it('selects the newest urgent notification for the main area', () => {
    const urgentOld = makeNotification({
      id: 2,
      priority: 'urgent',
      published_at: '2026-12-05T09:00:00Z',
    })
    const urgentNew = makeNotification({
      id: 3,
      priority: 'urgent',
      published_at: '2026-12-05T09:30:00Z',
    })
    const normal = makeNotification({ id: 1 })
    expect(selectMainNotification([normal, urgentOld, urgentNew], NOW)?.id).toBe(3)
  })

  it('excludes revoked notifications from the current list', () => {
    const active = makeNotification({ id: 1 })
    const revoked = makeNotification({ id: 2, status: 'revoked' })
    expect(currentNotifications([active, revoked], NOW).map((item) => item.id)).toEqual([1])
  })
})

describe('parseServerTimestamp', () => {
  it('treats a timestamp without an offset as UTC', () => {
    expect(parseServerTimestamp('2026-12-05T10:00:00')).toBe(
      Date.parse('2026-12-05T10:00:00Z'),
    )
  })

  it('preserves an explicit offset', () => {
    expect(parseServerTimestamp('2026-12-05T18:00:00+08:00')).toBe(
      Date.parse('2026-12-05T10:00:00Z'),
    )
  })
})

describe('formatRemaining', () => {
  it('formats seconds and minutes', () => {
    expect(formatRemaining(0)).toBe('0 秒')
    expect(formatRemaining(45)).toBe('45 秒')
    expect(formatRemaining(605)).toBe('10 分 05 秒')
  })
})
