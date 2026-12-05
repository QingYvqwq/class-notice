import {
  isPermissionGranted,
  requestPermission,
  sendNotification,
} from '@tauri-apps/plugin-notification'

import { isTauriRuntime } from './credential-store'

let permissionRequested = false

export async function ensureDesktopNotifications(): Promise<boolean> {
  if (!isTauriRuntime()) {
    return false
  }
  try {
    let granted = await isPermissionGranted()
    if (!granted && !permissionRequested) {
      permissionRequested = true
      const permission = await requestPermission()
      granted = permission === 'granted'
    }
    return granted
  } catch (error) {
    console.warn('系统通知权限检查失败', error)
    return false
  }
}

export async function pushDesktopNotification(title: string, body: string): Promise<void> {
  if (!isTauriRuntime()) {
    return
  }
  if (!(await ensureDesktopNotifications())) {
    return
  }
  try {
    sendNotification({ title, body })
  } catch (error) {
    console.warn('系统通知发送失败', error)
  }
}
