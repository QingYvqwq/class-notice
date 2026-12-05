import { invoke } from '@tauri-apps/api/core'

import type { TeacherCredential } from './types'

const ACCOUNT = 'teacher-session'
const BROWSER_KEY = 'class-notice:teacher-session'

export function isTauriRuntime(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window
}

export function credentialStorageLabel(): string {
  return isTauriRuntime()
    ? 'Windows 凭据管理器'
    : '浏览器本地存储（开发模式，非生产安全存储）'
}

export async function loadTeacherCredential(): Promise<TeacherCredential | null> {
  const raw = isTauriRuntime()
    ? await invoke<string | null>('load_secret', { account: ACCOUNT })
    : (() => {
        try {
          return window.localStorage.getItem(BROWSER_KEY)
        } catch {
          return null
        }
      })()
  if (!raw) {
    return null
  }
  try {
    const value = JSON.parse(raw) as Partial<TeacherCredential>
    return typeof value.token === 'string' && value.token ? { token: value.token } : null
  } catch {
    return null
  }
}

export async function saveTeacherCredential(credential: TeacherCredential): Promise<void> {
  const raw = JSON.stringify(credential)
  if (isTauriRuntime()) {
    await invoke('save_secret', { account: ACCOUNT, secret: raw })
    return
  }
  window.localStorage.setItem(BROWSER_KEY, raw)
}

export async function clearTeacherCredential(): Promise<void> {
  if (isTauriRuntime()) {
    await invoke('delete_secret', { account: ACCOUNT })
    return
  }
  try {
    window.localStorage.removeItem(BROWSER_KEY)
  } catch {
    // Nothing to clear.
  }
}
