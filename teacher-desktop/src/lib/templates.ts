import type { NotificationCategory, NotificationPriority } from './types'

export interface NotificationTemplate {
  id: string
  name: string
  title: string
  body: string
  category: NotificationCategory
  priority: NotificationPriority
  builtIn: boolean
}

const STORAGE_KEY = 'class-notice:teacher-templates'
const MAX_CUSTOM_TEMPLATES = 50

const CATEGORIES: NotificationCategory[] = [
  'homework',
  'teaching',
  'exam',
  'temporary',
  'school',
  'other',
]
const PRIORITIES: NotificationPriority[] = ['normal', 'important', 'urgent']

export const BUILT_IN_TEMPLATES: NotificationTemplate[] = [
  {
    id: 'builtin-homework',
    name: '作业提醒',
    title: '作业提醒',
    body: '今天的作业：\n\n提交时间：\n注意事项：',
    category: 'homework',
    priority: 'normal',
    builtIn: true,
  },
  {
    id: 'builtin-exam',
    name: '考试安排',
    title: '考试安排',
    body: '考试科目：\n考试时间：\n考场：\n需要携带：',
    category: 'exam',
    priority: 'important',
    builtIn: true,
  },
  {
    id: 'builtin-temporary',
    name: '临时调整',
    title: '临时安排调整',
    body: '调整原因：\n调整内容：\n执行时间：',
    category: 'temporary',
    priority: 'important',
    builtIn: true,
  },
  {
    id: 'builtin-school',
    name: '学校通知',
    title: '学校通知',
    body: '',
    category: 'school',
    priority: 'normal',
    builtIn: true,
  },
  {
    id: 'builtin-urgent',
    name: '紧急提醒',
    title: '紧急通知',
    body: '请立即关注：\n',
    category: 'temporary',
    priority: 'urgent',
    builtIn: true,
  },
]

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function normalizeTemplate(value: unknown): NotificationTemplate | null {
  if (!isRecord(value)) {
    return null
  }
  const name = typeof value.name === 'string' ? value.name.trim().slice(0, 60) : ''
  const title = typeof value.title === 'string' ? value.title.trim().slice(0, 200) : ''
  const body = typeof value.body === 'string' ? value.body : ''
  const category = value.category as NotificationCategory
  const priority = value.priority as NotificationPriority
  if (!name || !title) {
    return null
  }
  if (!CATEGORIES.includes(category) || !PRIORITIES.includes(priority)) {
    return null
  }
  return {
    id:
      typeof value.id === 'string' && value.id
        ? value.id
        : `custom-${name}-${title}`.slice(0, 100),
    name,
    title,
    body,
    category,
    priority,
    builtIn: false,
  }
}

export function normalizeCustomTemplates(value: unknown): NotificationTemplate[] {
  if (!Array.isArray(value)) {
    return []
  }
  const result: NotificationTemplate[] = []
  const seen = new Set<string>()
  for (const item of value) {
    const template = normalizeTemplate(item)
    if (!template || seen.has(template.id)) {
      continue
    }
    seen.add(template.id)
    result.push(template)
    if (result.length >= MAX_CUSTOM_TEMPLATES) {
      break
    }
  }
  return result
}

export function loadCustomTemplates(): NotificationTemplate[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    return raw ? normalizeCustomTemplates(JSON.parse(raw)) : []
  } catch {
    return []
  }
}

export function saveCustomTemplates(templates: NotificationTemplate[]): boolean {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(normalizeCustomTemplates(templates)),
    )
    return true
  } catch {
    return false
  }
}

export function createCustomTemplate(input: {
  name: string
  title: string
  body: string
  category: NotificationCategory
  priority: NotificationPriority
}): NotificationTemplate | null {
  const name = input.name.trim().slice(0, 60)
  const title = input.title.trim().slice(0, 200)
  if (!name || !title) {
    return null
  }
  const random =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`
  return {
    id: `custom-${random}`,
    name,
    title,
    body: input.body,
    category: input.category,
    priority: input.priority,
    builtIn: false,
  }
}
