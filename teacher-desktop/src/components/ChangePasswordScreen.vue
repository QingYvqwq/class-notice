<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  busy: boolean
  error: string | null
  displayName: string
}>()

const emit = defineEmits<{
  (event: 'submit', currentPassword: string, newPassword: string): void
  (event: 'cancel'): void
}>()

const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const localError = ref<string | null>(null)

const message = computed(() => localError.value ?? props.error)

function submit(): void {
  localError.value = null
  if (!currentPassword.value) {
    localError.value = '请输入当前密码'
    return
  }
  if (!newPassword.value) {
    localError.value = '请输入新密码'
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
  <main class="auth-screen">
    <section class="auth-card compact">
      <div class="auth-intro">
        <p class="eyebrow">Class Notice · 教师端</p>
        <h1>修改临时密码</h1>
        <p class="auth-lead">
          {{ displayName }}，这是首次登录。请设置自己的密码后再进入工作区。
        </p>
        <p class="auth-hint">
          密码强度策略仍为 PENDING；当前只要求非空，并会撤销其他设备上的旧会话。
        </p>
      </div>

      <form class="auth-form" @submit.prevent="submit">
        <h2>设置新密码</h2>
        <label class="field">
          <span>当前密码</span>
          <input
            v-model="currentPassword"
            type="password"
            autocomplete="current-password"
            :disabled="busy"
          />
        </label>
        <label class="field">
          <span>新密码</span>
          <input
            v-model="newPassword"
            type="password"
            autocomplete="new-password"
            :disabled="busy"
          />
        </label>
        <label class="field">
          <span>确认新密码</span>
          <input
            v-model="confirmPassword"
            type="password"
            autocomplete="new-password"
            :disabled="busy"
          />
        </label>

        <p v-if="message" class="form-error" role="alert">{{ message }}</p>

        <button class="primary-button block" type="submit" :disabled="busy">
          {{ busy ? '正在保存…' : '保存并进入工作区' }}
        </button>
        <button type="button" class="text-button" :disabled="busy" @click="$emit('cancel')">
          退出登录
        </button>
      </form>
    </section>
  </main>
</template>
