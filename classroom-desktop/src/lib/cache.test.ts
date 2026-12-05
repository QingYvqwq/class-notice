import { describe, expect, it } from 'vitest'

import { parseCacheState } from './cache'

const VALID_STATE = {
  schemaVersion: 1,
  classId: 12,
  notifications: {},
  syncCursor: 42,
  lastSyncAt: '2026-12-05T10:00:00Z',
  reportedEvents: ['cls:device:delivered:1:v1'],
  updatedAt: '2026-12-05T10:00:00Z',
}

describe('parseCacheState', () => {
  it('accepts a valid cache payload', () => {
    expect(parseCacheState(JSON.stringify(VALID_STATE))).toMatchObject({
      classId: 12,
      syncCursor: 42,
      reportedEvents: ['cls:device:delivered:1:v1'],
    })
  })

  it('rejects unknown schema versions instead of guessing', () => {
    expect(
      parseCacheState(JSON.stringify({ ...VALID_STATE, schemaVersion: 2 })),
    ).toBeNull()
  })

  it('rejects corrupt JSON', () => {
    expect(parseCacheState('{not-json')).toBeNull()
    expect(parseCacheState(null)).toBeNull()
  })

  it('rejects a cache without a notification map', () => {
    expect(parseCacheState(JSON.stringify({ ...VALID_STATE, notifications: [] }))).toBeNull()
  })

  it('normalizes a negative cursor and filters non-string event keys', () => {
    const parsed = parseCacheState(
      JSON.stringify({
        ...VALID_STATE,
        syncCursor: -9,
        reportedEvents: ['valid', 3, null],
      }),
    )
    expect(parsed?.syncCursor).toBe(0)
    expect(parsed?.reportedEvents).toEqual(['valid'])
  })
})
