import { describe, expect, it } from 'vitest'

import { DEFAULT_SERVER_URL, PACKAGED_SERVER_URL, normalizeServerUrl } from './server-config'

describe('classroom server configuration', () => {
  it('uses the pilot HTTPS endpoint as the packaged default', () => {
    expect(DEFAULT_SERVER_URL).toBe('https://class.qingyv.top:51443')
    expect(PACKAGED_SERVER_URL).toBe(DEFAULT_SERVER_URL)
  })

  it('normalizes a trailing slash and rejects invalid input', () => {
    expect(normalizeServerUrl('https://class.qingyv.top:51443/')).toBe(
      'https://class.qingyv.top:51443',
    )
    expect(normalizeServerUrl('example.test')).toBeNull()
    expect(normalizeServerUrl('https://example.test?x=1')).toBeNull()
  })
})
