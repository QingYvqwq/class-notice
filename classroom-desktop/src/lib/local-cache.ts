/**
 * Phase 1 intentionally does not create a fake SQLite cache.
 * The real cache schema, migrations and corruption recovery arrive in Phase 3.
 */
export type LocalCacheState = 'not-configured' | 'ready'

export const localCacheState: LocalCacheState = 'not-configured'

export function localCacheStatusText(): string {
  return localCacheState === 'ready' ? '本地缓存已就绪' : '本地缓存将在阶段 3 接入'
}
