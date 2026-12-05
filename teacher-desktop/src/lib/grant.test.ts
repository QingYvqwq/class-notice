import { describe, expect, it } from 'vitest'

import { parseDeviceBindPayload, parseTeacherGrantPayload } from './grant'

describe('parseTeacherGrantPayload', () => {
  it('parses the classroom grant QR payload', () => {
    expect(
      parseTeacherGrantPayload(
        'class-notice://teacher-grant?enrollment=session-1&code=secret-code',
      ),
    ).toEqual({
      ok: true,
      enrollmentId: 'session-1',
      pairingCode: 'secret-code',
    })
  })

  it('rejects a different deep link purpose', () => {
    const result = parseTeacherGrantPayload(
      'class-notice://enroll?enrollment=session-1&code=secret-code',
    )
    expect(result).toMatchObject({ ok: false })
  })

  it('rejects missing fields and malformed input', () => {
    expect(parseTeacherGrantPayload('')).toMatchObject({ ok: false })
    expect(parseTeacherGrantPayload('not a url')).toMatchObject({ ok: false })
    expect(
      parseTeacherGrantPayload('class-notice://teacher-grant?enrollment=session-1'),
    ).toMatchObject({ ok: false })
  })

  it('trims surrounding whitespace', () => {
    const result = parseTeacherGrantPayload(
      '  class-notice://teacher-grant?enrollment=session-2&code=code-2  ',
    )
    expect(result.ok).toBe(true)
  })

  it('parses the classroom first-pairing QR payload separately', () => {
    expect(
      parseDeviceBindPayload('class-notice://enroll?enrollment=session-3&code=bind-code'),
    ).toEqual({
      ok: true,
      enrollmentId: 'session-3',
      pairingCode: 'bind-code',
    })
    expect(
      parseDeviceBindPayload(
        'class-notice://teacher-grant?enrollment=session-3&code=bind-code',
      ),
    ).toMatchObject({ ok: false })
  })
})
