let audioContext: AudioContext | null = null

function getAudioContext(): AudioContext | null {
  if (typeof window === 'undefined') {
    return null
  }
  const Constructor =
    window.AudioContext ??
    (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!Constructor) {
    return null
  }
  if (!audioContext) {
    audioContext = new Constructor()
  }
  return audioContext
}

/**
 * 重要通知的轻提示音。只使用本地合成音，不加载外部音频。
 * 浏览器自动播放策略可能阻止首次发声；失败时保持静默，不伪造提示。
 */
export function playImportantTone(): void {
  const context = getAudioContext()
  if (!context) {
    return
  }
  const play = () => {
    const start = context.currentTime + 0.02
    const gain = context.createGain()
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.exponentialRampToValueAtTime(0.09, start + 0.02)
    gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.45)
    gain.connect(context.destination)
    const oscillator = context.createOscillator()
    oscillator.type = 'sine'
    oscillator.frequency.setValueAtTime(660, start)
    oscillator.frequency.setValueAtTime(880, start + 0.18)
    oscillator.connect(gain)
    oscillator.start(start)
    oscillator.stop(start + 0.5)
  }
  if (context.state === 'suspended') {
    void context
      .resume()
      .then(() => {
        if (context.state === 'running') {
          play()
        }
      })
      .catch(() => undefined)
    return
  }
  play()
}
