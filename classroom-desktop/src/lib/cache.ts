import type { ClassroomCacheState } from './types'
import { isTauriRuntime } from './credential-store'

export type CacheMode = 'sqlite' | 'indexeddb' | 'memory'

export interface CacheAdapter {
  mode: CacheMode
  label: string
  load(): Promise<ClassroomCacheState | null>
  save(state: ClassroomCacheState): Promise<void>
  clear(): Promise<void>
}

const SQLITE_PATH = 'sqlite:class-notice.db'
const CREATE_TABLE = `CREATE TABLE IF NOT EXISTS classroom_cache (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL
)`

const INDEXED_DB_NAME = 'class-notice-classroom'
const INDEXED_DB_STORE = 'cache'
const INDEXED_DB_KEY = 'state'

export function parseCacheState(raw: string | null): ClassroomCacheState | null {
  if (!raw) {
    return null
  }
  try {
    const value = JSON.parse(raw) as Partial<ClassroomCacheState>
    if (value.schemaVersion !== 1) {
      return null
    }
    if (value.classId !== null && typeof value.classId !== 'number') {
      return null
    }
    if (
      !value.notifications ||
      typeof value.notifications !== 'object' ||
      Array.isArray(value.notifications)
    ) {
      return null
    }
    if (typeof value.syncCursor !== 'number' || !Number.isFinite(value.syncCursor)) {
      return null
    }
    return {
      schemaVersion: 1,
      classId: value.classId ?? null,
      notifications: value.notifications,
      syncCursor: Math.max(0, Math.floor(value.syncCursor)),
      lastSyncAt: typeof value.lastSyncAt === 'string' ? value.lastSyncAt : null,
      reportedEvents: Array.isArray(value.reportedEvents)
        ? value.reportedEvents.filter((item): item is string => typeof item === 'string')
        : [],
      updatedAt: typeof value.updatedAt === 'string' ? value.updatedAt : new Date().toISOString(),
    }
  } catch {
    return null
  }
}

async function createSqliteCache(): Promise<CacheAdapter> {
  const { default: Database } = await import('@tauri-apps/plugin-sql')
  const database = await Database.load(SQLITE_PATH)
  await database.execute(CREATE_TABLE)
  return {
    mode: 'sqlite',
    label: 'SQLite 本地缓存',
    async load() {
      const rows = await database.select<{ payload: string }[]>(
        'SELECT payload FROM classroom_cache WHERE id = 1',
      )
      return parseCacheState(rows[0]?.payload ?? null)
    },
    async save(state) {
      await database.execute(
        `INSERT INTO classroom_cache (id, payload, updated_at) VALUES (1, $1, $2)
         ON CONFLICT(id) DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at`,
        [JSON.stringify(state), new Date().toISOString()],
      )
    },
    async clear() {
      await database.execute('DELETE FROM classroom_cache WHERE id = 1')
    },
  }
}

let indexedDbPromise: Promise<IDBDatabase> | null = null

function openIndexedDb(): Promise<IDBDatabase> {
  if (typeof indexedDB === 'undefined') {
    return Promise.reject(new Error('IndexedDB 不可用'))
  }
  if (!indexedDbPromise) {
    indexedDbPromise = new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open(INDEXED_DB_NAME, 1)
      request.onupgradeneeded = () => {
        const database = request.result
        if (!database.objectStoreNames.contains(INDEXED_DB_STORE)) {
          database.createObjectStore(INDEXED_DB_STORE)
        }
      }
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error ?? new Error('IndexedDB 打开失败'))
    })
  }
  return indexedDbPromise
}

function requestResult<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error ?? new Error('IndexedDB 操作失败'))
  })
}

async function createIndexedDbCache(): Promise<CacheAdapter> {
  const database = await openIndexedDb()
  return {
    mode: 'indexeddb',
    label: 'IndexedDB 开发缓存（非 SQLite）',
    async load() {
      const transaction = database.transaction(INDEXED_DB_STORE, 'readonly')
      const store = transaction.objectStore(INDEXED_DB_STORE)
      const raw = await requestResult(store.get(INDEXED_DB_KEY))
      return parseCacheState(typeof raw === 'string' ? raw : null)
    },
    async save(state) {
      const transaction = database.transaction(INDEXED_DB_STORE, 'readwrite')
      const store = transaction.objectStore(INDEXED_DB_STORE)
      await requestResult(store.put(JSON.stringify(state), INDEXED_DB_KEY))
    },
    async clear() {
      const transaction = database.transaction(INDEXED_DB_STORE, 'readwrite')
      const store = transaction.objectStore(INDEXED_DB_STORE)
      await requestResult(store.delete(INDEXED_DB_KEY))
    },
  }
}

function createMemoryCache(): CacheAdapter {
  let raw: string | null = null
  return {
    mode: 'memory',
    label: '临时内存缓存（不可跨重启）',
    async load() {
      return parseCacheState(raw)
    },
    async save(state) {
      raw = JSON.stringify(state)
    },
    async clear() {
      raw = null
    },
  }
}

/**
 * Tauri 运行时优先使用 SQLite；插件不可用时回退到 IndexedDB，
 * 浏览器开发模式使用 IndexedDB。两种模式都会在界面中明确标注。
 */
export async function openCache(): Promise<CacheAdapter> {
  if (isTauriRuntime()) {
    try {
      return await createSqliteCache()
    } catch (error) {
      console.warn('SQLite 缓存不可用，回退到 IndexedDB', error)
    }
  }
  try {
    return await createIndexedDbCache()
  } catch (error) {
    console.warn('IndexedDB 缓存不可用，使用内存缓存', error)
    return createMemoryCache()
  }
}
