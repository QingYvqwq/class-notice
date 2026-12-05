<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

import QrCameraScanner from '@/components/QrCameraScanner.vue'
import type { ClassInfo } from '@/lib/types'

const props = defineProps<{
  classes: ClassInfo[]
  busy: boolean
  error: string | null
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'submit', payload: string, classId: number): void
}>()

const payloadText = ref('')
const classId = ref<number | null>(props.classes[0]?.id ?? null)
const localError = ref<string | null>(null)

function handleDecoded(payload: string): void {
  payloadText.value = payload
  localError.value = null
}

function submitPayload(): void {
  const value = payloadText.value.trim()
  if (!value) {
    localError.value = '请扫描或粘贴教室端配对二维码'
    return
  }
  if (classId.value == null) {
    localError.value = '请选择要绑定的班级'
    return
  }
  localError.value = null
  emit('submit', value, classId.value)
}

function close(): void {
  emit('close')
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close()
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))
</script>

<template>
  <div class="overlay" role="dialog" aria-modal="true" aria-label="绑定教室设备" @click.self="close">
    <section class="device-grant-dialog">
      <header class="dialog-head">
        <div>
          <p class="eyebrow">首次绑定</p>
          <h2>绑定教室设备</h2>
        </div>
        <button class="icon-button" type="button" aria-label="关闭绑定设备" @click="close">×</button>
      </header>

      <p class="muted-text">
        在教室端生成配对二维码后扫描。只有该班级当前班主任可以完成首次绑定；一个班级只能绑定一台教室设备。
      </p>

      <label class="field">
        <span>绑定到班级</span>
        <select v-model.number="classId" :disabled="busy || classes.length === 0">
          <option v-if="classes.length === 0" :value="null" disabled>没有可绑定的班级范围</option>
          <option v-for="item in classes" :key="item.id" :value="item.id">
            {{ item.name }}
          </option>
        </select>
      </label>

      <QrCameraScanner :disabled="busy" @decoded="handleDecoded" />

      <label class="field">
        <span>或粘贴完整配对内容</span>
        <textarea
          v-model="payloadText"
          rows="3"
          placeholder="class-notice://enroll?enrollment=...&code=..."
          :disabled="busy"
        />
      </label>

      <p v-if="localError" class="form-error" role="alert">{{ localError }}</p>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>

      <footer class="dialog-actions">
        <button class="primary-button" type="button" :disabled="busy" @click="submitPayload">
          {{ busy ? '正在绑定…' : '确认绑定' }}
        </button>
        <button class="secondary-button" type="button" :disabled="busy" @click="close">取消</button>
      </footer>
    </section>
  </div>
</template>
