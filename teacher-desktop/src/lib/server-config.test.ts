import { describe, expect, it } from 'vitest'

import { DEFAULT_SERVER_URL, PACKAGED_SERVER_URL, normalizeServerUrl } from './server-config'

describe('server configuration', () => {
  it('uses the pilot HTTPS endpoint as the packaged default', () => {
    expect(DEFAULT_SERVER_URL).toBe('https://class.qingyv.top:51443')
    expect(PACKAGED_SERVER_URL).toBe(DEFAULT_SERVER_URL)
  })

  it('normalizes a trailing slash and surrounding spaces', () => {
    expect(normalizeServerUrl(' https://class.qingyv.top:51443/ ')).toBe(
      'https://class.qingyv.top:51443',
    )
  })

  it('rejects missing schemes, non-http schemes and query strings', () => {
    expect(normalizeServerUrl('class.qingyv.top:51443')).toBeNull()
    expect(normalizeServerUrl('ftp://example.test/')).toBeNull()
    expect(normalizeServerUrl('https://example.test/api?x=1')).toBeNull()
  })

  it('keeps a path prefix for reverse-proxied deployments', () => {
    expect(normalizeServerUrl('https://example.test:8443/notice/')).toBe(
      'https://example.test:8443/notice',
    )
  })
})
