import { invoke } from '@tauri-apps/api/core'

import type { DeviceCredentialRecord } from './types'

const ACCOUNT = 'device-credential'
const BROWSER_KEY = 'class-notice:device-credential'

export type CredentialStorageMode = 'windows-credential-manager' | 'browser-local'

export function isTauriRuntime(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window
}

export function credentialStorageMode(): CredentialStorageMode {
  return isTauriRuntime() ? 'windows-credential-manager' : 'browser-local'
}

export function credentialStorageLabel(): string {
  return isTauriRuntime()
    ? 'Windows 凭据管理器'
    : '浏览器本地存储（开发模式，非生产安全存储）'
}

function parseRecord(raw: string | null): DeviceCredentialRecord | null {
  if (!raw) {
    return null
  }
  try {
    const value = JSON.parse(raw) as Partial<DeviceCredentialRecord>
    if (typeof value.installationId !== 'string' || !value.installationId) {
      return null
    }
    return {
      installationId: value.installationId,
      enrollmentId: typeof value.enrollmentId === 'string' ? value.enrollmentId : undefined,
      enrollmentSecret:
        typeof value.enrollmentSecret === 'string' ? value.enrollmentSecret : undefined,
      enrollmentQrPayload:
        typeof value.enrollmentQrPayload === 'string' ? value.enrollmentQrPayload : undefined,
      enrollmentExpiresAt:
        typeof value.enrollmentExpiresAt === 'string' ? value.enrollmentExpiresAt : undefined,
      classId: typeof value.classId === 'number' ? value.classId : undefined,
      devicePublicId:
        typeof value.devicePublicId === 'string' ? value.devicePublicId : undefined,
    }
  } catch {
    return null
  }
}

export async function loadCredentialRecord(): Promise<DeviceCredentialRecord | null> {
  if (isTauriRuntime()) {
    const raw = await invoke<string | null>('load_secret', { account: ACCOUNT })
    return parseRecord(raw)
  }
  try {
    return parseRecord(window.localStorage.getItem(BROWSER_KEY))
  } catch {
    return null
  }
}

export async function saveCredentialRecord(record: DeviceCredentialRecord): Promise<void> {
  const raw = JSON.stringify(record)
  if (isTauriRuntime()) {
    await invoke('save_secret', { account: ACCOUNT, secret: raw })
    return
  }
  window.localStorage.setItem(BROWSER_KEY, raw)
}

export async function clearCredentialRecord(): Promise<void> {
  if (isTauriRuntime()) {
    await invoke('delete_secret', { account: ACCOUNT })
    return
  }
  try {
    window.localStorage.removeItem(BROWSER_KEY)
  } catch {
    // Nothing else to clear when storage is unavailable.
  }
}

export function newInstallationId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  const random = Math.random().toString(36).slice(2)
  return `install-${Date.now()}-${random}`
}
