<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps<{
  busy: boolean
  error: string | null
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'submit', currentPassword: string, newPassword: string): void
}>()

const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const localError = ref<string | null>(null)
const message = computed(() => localError.value ?? props.error)

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))

function submit(): void {
  localError.value = null
  if (!currentPassword.value || !newPassword.value) {
    localError.value = '请填写当前密码和新密码'
    return
  }
  if (newPassword.value === currentPassword.value) {
    localError.value = '新密码不能与当前密码相同'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    localError.value = '两次输入的新密码不一致'
    return
  }
  emit('submit', currentPassword.value, newPassword.value)
}
</script>

<template>
  <div class="overlay overlay-top" role="dialog" aria-modal="true" aria-label="修改密码" @click.self="$emit('close')">
    <section class="dialog small-dialog">
      <header class="dialog-head">
        <div>
          <p class="eyebrow">账号安全</p>
          <h2>修改密码</h2>
        </div>
        <button class="icon-button" type="button" aria-label="关闭" @click="$emit('close')">×</button>
      </header>
      <form class="editor-form" @submit.prevent="submit">
        <label class="field">
          <span>当前密码</span>
          <input v-model="currentPassword" type="password" autocomplete="current-password" :disabled="busy" />
        </label>
        <label class="field">
          <span>新密码</span>
          <input v-model="newPassword" type="password" autocomplete="new-password" :disabled="busy" />
        </label>
        <label class="field">
          <span>确认新密码</span>
          <input v-model="confirmPassword" type="password" autocomplete="new-password" :disabled="busy" />
        </label>
        <p v-if="message" class="form-error" role="alert">{{ message }}</p>
        <p class="form-hint">密码强度策略仍为 PENDING；保存后会撤销其他设备上的旧会话。</p>
        <div class="editor-actions">
          <button class="primary-button" type="submit" :disabled="busy">
            {{ busy ? '正在保存…' : '保存新密码' }}
          </button>
          <button class="secondary-button" type="button" :disabled="busy" @click="$emit('close')">取消</button>
        </div>
      </form>
    </section>
  </div>
</template>
