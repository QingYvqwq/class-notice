<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

import QrCameraScanner from '@/components/QrCameraScanner.vue'

defineProps<{
  busy: boolean
  error: string | null
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'submit', payload: string): void
}>()

const payloadText = ref('')

function handleDecoded(payload: string): void {
  payloadText.value = payload
  emit('submit', payload)
}

function submitPayload(): void {
  const value = payloadText.value.trim()
  if (value) {
    emit('submit', value)
  }
}

function close(): void {
  emit('close')
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <div class="overlay" role="dialog" aria-modal="true" aria-label="教师设备授权" @click.self="close">
    <section class="device-grant-dialog">
      <header class="dialog-head">
        <div>
          <p class="eyebrow">设备授权</p>
          <h2>扫描教室端授权二维码</h2>
        </div>
        <button class="icon-button" type="button" aria-label="关闭设备授权" @click="close">×</button>
      </header>

      <p class="muted-text">
        在教室端点击“教师授权”生成一次性二维码，再用本机摄像头扫描。授权仅增加本班通知的查看、确认和转告权限，不包含设备管理权限。
      </p>

      <QrCameraScanner :disabled="busy" @decoded="handleDecoded" />

      <label class="field">
        <span>或粘贴完整授权内容</span>
        <textarea
          v-model="payloadText"
          rows="3"
          placeholder="class-notice://teacher-grant?enrollment=...&code=..."
          :disabled="busy"
        />
      </label>

      <p v-if="error" class="form-error" role="alert">{{ error }}</p>

      <footer class="dialog-actions">
        <button
          class="primary-button"
          type="button"
          :disabled="busy || !payloadText.trim()"
          @click="submitPayload"
        >
          {{ busy ? '正在授权…' : '确认授权' }}
        </button>
        <button class="secondary-button" type="button" :disabled="busy" @click="close">取消</button>
      </footer>
    </section>
  </div>
</template>
