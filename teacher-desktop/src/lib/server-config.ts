export const DEFAULT_SERVER_URL = 'https://class.qingyv.top:51443'

const STORAGE_KEY = 'class-notice:teacher-server-url'
const CONNECTION_TIMEOUT_MS = 8000

export function normalizeServerUrl(value: string | null | undefined): string | null {
  const trimmed = (value ?? '').trim()
  if (!trimmed || !/^https?:\/\//i.test(trimmed)) {
    return null
  }
  try {
    const url = new URL(trimmed)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') {
      return null
    }
    if (url.search || url.hash) {
      return null
    }
    const path = url.pathname.replace(/\/+$/, '')
    return `${url.protocol}//${url.host}${path === '/' ? '' : path}`
  } catch {
    return null
  }
}

export const PACKAGED_SERVER_URL =
  normalizeServerUrl(import.meta.env.VITE_API_BASE_URL) ?? DEFAULT_SERVER_URL

export function loadServerUrl(): string {
  try {
    const saved = normalizeServerUrl(window.localStorage.getItem(STORAGE_KEY))
    return saved ?? PACKAGED_SERVER_URL
  } catch {
    return PACKAGED_SERVER_URL
  }
}

export function persistServerUrl(value: string): void {
  window.localStorage.setItem(STORAGE_KEY, value)
}

export function clearPersistedServerUrl(): void {
  try {
    window.localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Storage unavailable: the packaged default still applies.
  }
}

export interface ServerTestResult {
  ok: boolean
  message: string
}

export async function testServerConnection(value: string): Promise<ServerTestResult> {
  const normalized = normalizeServerUrl(value)
  if (!normalized) {
    return { ok: false, message: '请输入以 http:// 或 https:// 开头的服务器地址' }
  }
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), CONNECTION_TIMEOUT_MS)
  try {
    const response = await fetch(`${normalized}/health/ready`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    })
    if (!response.ok) {
      return { ok: false, message: `服务端返回 HTTP ${response.status}` }
    }
    let payload: { status?: string } | null = null
    try {
      payload = (await response.json()) as { status?: string }
    } catch {
      // A proxy may return HTML; treat a 2xx without the expected payload as suspicious.
    }
    if (payload?.status !== 'ok') {
      return { ok: false, message: '服务端已响应，但健康检查格式不符合预期' }
    }
    return { ok: true, message: '服务端连接正常' }
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      return { ok: false, message: '连接超时，请检查服务器地址和网络' }
    }
    return {
      ok: false,
      message: '无法连接服务器。请检查地址、网络和桌面端跨域配置',
    }
  } finally {
    window.clearTimeout(timeout)
  }
}
