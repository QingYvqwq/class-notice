import { describe, expect, it } from 'vitest'

import { reconnectDelaySeconds } from './backoff'

describe('reconnectDelaySeconds', () => {
  it('follows the confirmed 2/4/8/16/30 second schedule', () => {
    expect([0, 1, 2, 3, 4].map(reconnectDelaySeconds)).toEqual([2, 4, 8, 16, 30])
  })

  it('stays at 30 seconds for later attempts', () => {
    expect(reconnectDelaySeconds(5)).toBe(30)
    expect(reconnectDelaySeconds(99)).toBe(30)
  })

  it('treats invalid negative attempts as the first retry', () => {
    expect(reconnectDelaySeconds(-3)).toBe(2)
  })
})
