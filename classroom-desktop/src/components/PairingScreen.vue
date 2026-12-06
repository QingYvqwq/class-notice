<script setup lang="ts">
import { computed } from 'vue'

import ServerSettings from '@/components/ServerSettings.vue'
import { formatRemaining } from '@/lib/notification-logic'
import type { EnrollmentSession } from '@/lib/types'

const props = defineProps<{
  phase: 'boot' | 'unpaired' | 'pairing' | 'active'
  qrDataUrl: string | null
  enrollment: EnrollmentSession | null
  remainingSeconds: number
  error: string | null
  storageLabel: string
  cacheLabel: string
  serverUrl: string
  defaultServerUrl: string
  serverSettingsOpen: boolean
  serverTestBusy: boolean
  serverMessage: string | null
  serverMessageKind: 'success' | 'error' | 'info'
}>()

defineEmits<{
  (event: 'pair'): void
  (event: 'toggleServerSettings'): void
  (event: 'testServer', url: string): void
  (event: 'saveServer', url: string): void
  (event: 'resetServer'): void
}>()

const shortId = computed(() =>
  props.enrollment ? props.enrollment.enrollment_id.slice(0, 8) : '',
)
const expired = computed(
  () => props.phase === 'pairing' && props.remainingSeconds <= 0,
)
const waiting = computed(
  () => props.phase === 'pairing' && !!props.qrDataUrl && !expired.value,
)
</script>

<template>
  <main class="pairing-screen">
    <section class="pairing-card">
      <div class="pairing-copy">
        <p class="eyebrow">Class Notice · 教室端</p>
        <h1>将这台设备绑定到班级</h1>
        <p class="intro">
          配对二维码只用于一次性绑定，不包含长期设备密钥。请由当前班主任使用教师端扫描并确认班级。
        </p>

        <ol class="steps">
          <li><span>1</span>打开教师端并登录班主任账号</li>
          <li><span>2</span>扫描右侧二维码，选择要绑定的班级</li>
          <li><span>3</span>绑定成功后，本页会自动进入通知展示</li>
        </ol>

        <div v-if="error" class="alert" role="alert">
          <strong>未能完成配对</strong>
          <p>{{ error }}</p>
        </div>

        <div v-if="waiting" class="pairing-wait">
          <span class="waiting-mark" aria-hidden="true" />
          <div>
            <strong>等待班主任扫码</strong>
            <p>
              二维码剩余有效时间 {{ formatRemaining(remainingSeconds) }}
              <template v-if="shortId">· 会话 {{ shortId }}</template>
            </p>
          </div>
        </div>
        <div v-else-if="expired" class="pairing-wait expired">
          <div>
            <strong>二维码已过期</strong>
            <p>请重新生成二维码后再绑定。</p>
          </div>
        </div>

        <button class="primary-button" type="button" @click="$emit('pair')">
          {{ phase === 'pairing' && qrDataUrl ? '重新生成二维码' : '生成配对二维码' }}
        </button>

        <dl class="storage-note">
          <div>
            <dt>设备凭证存储</dt>
            <dd>{{ storageLabel }}</dd>
          </div>
          <div>
            <dt>本地缓存</dt>
            <dd>{{ cacheLabel }}</dd>
          </div>
        </dl>

        <p v-if="storageLabel.includes('浏览器')" class="dev-warning">
          当前通过浏览器开发模式运行；设备凭证保存在浏览器本地存储，仅用于开发联调，不能作为生产安全存储。
        </p>

        <ServerSettings
          :server-url="serverUrl"
          :default-server-url="defaultServerUrl"
          :expanded="serverSettingsOpen"
          :busy="serverTestBusy"
          :message="serverMessage"
          :message-kind="serverMessageKind"
          @toggle="$emit('toggleServerSettings')"
          @test="$emit('testServer', $event)"
          @save="$emit('saveServer', $event)"
          @reset="$emit('resetServer')"
        />
      </div>

      <div class="qr-column">
        <div class="qr-frame" :class="{ empty: !qrDataUrl }">
          <img
            v-if="qrDataUrl"
            :src="qrDataUrl"
            alt="设备配对二维码，请由班主任使用教师端扫描"
            width="360"
            height="360"
          />
          <p v-else>
            {{ phase === 'pairing' ? '正在生成二维码…' : '尚未生成配对二维码' }}
          </p>
        </div>
        <p class="qr-caption">教师端扫码后，本设备将只接收该班级的通知。</p>
      </div>
    </section>
  </main>
</template>
