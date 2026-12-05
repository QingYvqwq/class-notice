export interface HealthStatus {
  status: 'ok' | 'degraded' | 'error'
  checks: Record<string, string>
  version?: string
  time?: string
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: 'application/json', ...(init?.headers ?? {}) },
    ...init,
  })
  if (!response.ok) {
    let message = `请求失败（HTTP ${response.status}）`
    try {
      const body = (await response.json()) as { message?: string }
      if (body.message) message = body.message
    } catch {
      // keep the HTTP status message
    }
    throw new Error(message)
  }
  return (await response.json()) as T
}

export function getReadiness(): Promise<HealthStatus> {
  return request<HealthStatus>('/health/ready')
}
