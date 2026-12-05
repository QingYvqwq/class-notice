<script setup lang="ts">
import jsQR from 'jsqr'
import { onBeforeUnmount, ref } from 'vue'

const props = defineProps<{
  disabled?: boolean
}>()

const emit = defineEmits<{
  (event: 'decoded', payload: string): void
}>()

const cameraError = ref<string | null>(null)
const cameraActive = ref(false)
const cameraStarting = ref(false)
const video = ref<HTMLVideoElement | null>(null)
const canvas = ref<HTMLCanvasElement | null>(null)

let stream: MediaStream | null = null
let frameHandle: number | null = null

function stopCamera(): void {
  cameraActive.value = false
  cameraStarting.value = false
  if (frameHandle !== null) {
    cancelAnimationFrame(frameHandle)
    frameHandle = null
  }
  if (stream) {
    for (const track of stream.getTracks()) {
      track.stop()
    }
    stream = null
  }
  if (video.value) {
    video.value.srcObject = null
  }
}

function scanFrame(): void {
  if (!cameraActive.value) {
    return
  }
  const videoElement = video.value
  const canvasElement = canvas.value
  if (videoElement && canvasElement && videoElement.readyState >= 2) {
    const width = videoElement.videoWidth
    const height = videoElement.videoHeight
    if (width > 0 && height > 0) {
      const scale = Math.min(1, 800 / width)
      canvasElement.width = Math.floor(width * scale)
      canvasElement.height = Math.floor(height * scale)
      const context = canvasElement.getContext('2d', { willReadFrequently: true })
      if (context) {
        context.drawImage(videoElement, 0, 0, canvasElement.width, canvasElement.height)
        const image = context.getImageData(0, 0, canvasElement.width, canvasElement.height)
        const result = jsQR(image.data, image.width, image.height, {
          inversionAttempts: 'dontInvert',
        })
        if (result?.data) {
          stopCamera()
          emit('decoded', result.data)
          return
        }
      }
    }
  }
  frameHandle = requestAnimationFrame(scanFrame)
}

async function startCamera(): Promise<void> {
  if (props.disabled) {
    return
  }
  cameraError.value = null
  if (!navigator.mediaDevices?.getUserMedia) {
    cameraError.value = '当前环境不支持摄像头，请改用粘贴授权内容。'
    return
  }
  cameraStarting.value = true
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'environment' },
      audio: false,
    })
    if (!video.value) {
      throw new Error('视频组件尚未就绪')
    }
    video.value.srcObject = stream
    await video.value.play()
    cameraActive.value = true
    cameraStarting.value = false
    frameHandle = requestAnimationFrame(scanFrame)
  } catch (error) {
    stopCamera()
    cameraError.value = `无法访问摄像头：${error instanceof Error ? error.message : '未知错误'}。请允许摄像头权限，或粘贴授权内容。`
  }
}

onBeforeUnmount(stopCamera)
</script>

<template>
  <div class="scan-area">
    <video ref="video" class="scan-video" :class="{ active: cameraActive }" playsinline muted />
    <canvas ref="canvas" hidden />
    <div v-if="!cameraActive" class="scan-placeholder">
      <p>摄像头未启动</p>
      <button
        class="secondary-button compact"
        type="button"
        :disabled="cameraStarting || disabled"
        @click="startCamera"
      >
        {{ cameraStarting ? '正在启动摄像头…' : '启动摄像头扫描' }}
      </button>
    </div>
    <button v-else class="secondary-button compact scan-stop" type="button" @click="stopCamera">
      停止摄像头
    </button>
  </div>
  <p v-if="cameraError" class="form-error" role="alert">{{ cameraError }}</p>
</template>
