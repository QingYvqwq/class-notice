<script setup lang="ts">
import { ref } from 'vue'

import ServerSettings from '@/components/ServerSettings.vue'

defineProps<{
  busy: boolean
  error: string | null
  storageLabel: string
  serverUrl: string
  defaultServerUrl: string
  serverSettingsOpen: boolean
  serverTestBusy: boolean
  serverMessage: string | null
  serverMessageKind: 'success' | 'error' | 'info'
}>()

const emit = defineEmits<{
  (event: 'login', username: string, password: string): void
  (event: 'toggleServerSettings'): void
  (event: 'testServer', url: string): void
  (event: 'saveServer', url: string): void
  (event: 'resetServer'): void
}>()

const username = ref('')
const password = ref('')
const showPassword = ref(false)

function submit(): void {
  if (!username.value.trim() || !password.value) {
    return
  }
  emit('login', username.value, password.value)
}
</script>

<template>
  <main class="auth-screen">
    <section class="auth-card">
      <div class="auth-intro">
        <p class="eyebrow">Class Notice · 教师端</p>
        <h1>班级信息教师端</h1>
        <p class="auth-lead">
          登录后发布通知、查看版本与课堂状态。教师账号和班级范围由管理员分配。
        </p>
        <dl class="auth-facts">
          <div>
            <dt>会话存储</dt>
            <dd>{{ storageLabel }}</dd>
          </div>
          <div>
            <dt>会话期限</dt>
            <dd>桌面端会话不自动到期，可由管理员撤销</dd>
          </div>
        </dl>
      </div>

      <form class="auth-form" @submit.prevent="submit">
        <h2>登录</h2>
        <label class="field">
          <span>用户名</span>
          <input
            v-model="username"
            type="text"
            autocomplete="username"
            maxlength="100"
            :disabled="busy"
            autofocus
          />
        </label>
        <label class="field">
          <span>密码</span>
          <div class="password-input">
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="current-password"
              maxlength="512"
              :disabled="busy"
            />
            <button type="button" class="ghost-button small" @click="showPassword = !showPassword">
              {{ showPassword ? '隐藏' : '显示' }}
            </button>
          </div>
        </label>

        <p v-if="error" class="form-error" role="alert">{{ error }}</p>

        <button
          class="primary-button block"
          type="submit"
          :disabled="busy || !username.trim() || !password"
        >
          {{ busy ? '正在登录…' : '登录' }}
        </button>
        <p class="auth-hint">首次登录后必须修改临时密码。</p>

        <ServerSettings
          :server-url="serverUrl"
          :default-server-url="defaultServerUrl"
          :expanded="serverSettingsOpen"
          :busy="serverTestBusy"
          :message="serverMessage"
          :message-kind="serverMessageKind"
          :disabled="busy"
          @toggle="$emit('toggleServerSettings')"
          @test="$emit('testServer', $event)"
          @save="$emit('saveServer', $event)"
          @reset="$emit('resetServer')"
        />
      </form>
    </section>
  </main>
</template>
