import { describe, expect, it } from 'vitest'

import { reconnectDelaySeconds } from './backoff'

describe('reconnectDelaySeconds', () => {
  it('follows 2/4/8/16/30 seconds and then stays at 30', () => {
    expect([0, 1, 2, 3, 4, 5, 99].map(reconnectDelaySeconds)).toEqual([
      2, 4, 8, 16, 30, 30, 30,
    ])
  })

  it('treats negative attempts as the first retry', () => {
    expect(reconnectDelaySeconds(-2)).toBe(2)
  })
})
