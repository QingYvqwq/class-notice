export type GrantParseResult =
  | { ok: true; enrollmentId: string; pairingCode: string }
  | { ok: false; error: string }

function parseDeviceLink(
  value: string,
  purpose: 'teacher-grant' | 'enroll',
  label: string,
): GrantParseResult {
  const trimmed = value.trim()
  if (!trimmed) {
    return { ok: false, error: '请扫描二维码或粘贴完整授权内容' }
  }
  let parsed: URL
  try {
    parsed = new URL(trimmed)
  } catch {
    return { ok: false, error: '二维码内容格式不正确' }
  }
  if (parsed.protocol !== 'class-notice:' || parsed.hostname !== purpose) {
    return { ok: false, error: `不是${label}二维码` }
  }
  const enrollmentId = parsed.searchParams.get('enrollment')?.trim() ?? ''
  const pairingCode = parsed.searchParams.get('code')?.trim() ?? ''
  if (!enrollmentId || !pairingCode) {
    return { ok: false, error: '二维码内容缺少会话或授权码' }
  }
  return { ok: true, enrollmentId, pairingCode }
}

/**
 * 解析教室端展示的教师授权二维码内容：
 * class-notice://teacher-grant?enrollment=...&code=...
 */
export function parseTeacherGrantPayload(value: string): GrantParseResult {
  return parseDeviceLink(value, 'teacher-grant', '教师设备授权')
}

/**
 * 解析教室端首次配对二维码内容：
 * class-notice://enroll?enrollment=...&code=...
 */
export function parseDeviceBindPayload(value: string): GrantParseResult {
  return parseDeviceLink(value, 'enroll', '教室设备配对')
}
