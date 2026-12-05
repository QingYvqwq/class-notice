<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

import { formatRemaining } from '@/lib/notification-logic'
import type { TeacherGrantCode } from '@/lib/types'

defineProps<{
  code: TeacherGrantCode | null
  qrDataUrl: string | null
  remainingSeconds: number
  loading: boolean
  error: string | null
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'refresh'): void
}>()

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))
</script>

<template>
  <div
    class="overlay grant-overlay"
    role="dialog"
    aria-modal="true"
    aria-label="教师设备授权"
    @click.self="$emit('close')"
  >
    <section class="grant-dialog">
      <header class="overlay-head">
        <div>
          <p class="eyebrow">设备授权</p>
          <h2>允许任课教师接收本班通知</h2>
        </div>
        <button class="icon-button" type="button" aria-label="关闭教师授权" @click="$emit('close')">
          ×
        </button>
      </header>

      <p class="grant-intro">
        请任课教师使用教师端扫描下方二维码。授权只包含本班通知的查看、确认和转告权限，不包含设备管理权限；
        可由系统管理员或当前班主任撤销。
      </p>

      <div class="grant-body">
        <div class="qr-frame grant-qr" :class="{ empty: !qrDataUrl }">
          <img
            v-if="qrDataUrl"
            :src="qrDataUrl"
            alt="教师设备授权二维码，请使用教师端扫描"
            width="320"
            height="320"
          />
          <p v-else>{{ loading ? '正在生成授权码…' : '尚未生成授权码' }}</p>
        </div>

        <dl class="grant-meta">
          <div>
            <dt>有效期</dt>
            <dd>
              {{
                remainingSeconds > 0
                  ? `剩余 ${formatRemaining(remainingSeconds)}`
                  : '授权码已过期'
              }}
            </dd>
          </div>
          <div>
            <dt>会话</dt>
            <dd>{{ code ? code.enrollment_id.slice(0, 8) : '—' }}</dd>
          </div>
        </dl>
      </div>

      <p v-if="error" class="alert" role="alert">{{ error }}</p>

      <footer class="grant-actions">
        <button
          class="primary-button compact"
          type="button"
          :disabled="loading"
          @click="$emit('refresh')"
        >
          {{ code ? '重新生成' : '生成授权码' }}
        </button>
        <button class="secondary-button compact" type="button" @click="$emit('close')">关闭</button>
      </footer>
    </section>
  </div>
</template>
