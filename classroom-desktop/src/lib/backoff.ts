export const RECONNECT_DELAYS_SECONDS = [2, 4, 8, 16, 30] as const

export function reconnectDelaySeconds(attempt: number): number {
  const index = Math.min(
    Math.max(0, Math.floor(attempt)),
    RECONNECT_DELAYS_SECONDS.length - 1,
  )
  return RECONNECT_DELAYS_SECONDS[index]
}
