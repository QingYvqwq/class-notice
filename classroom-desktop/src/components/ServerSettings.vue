<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{
  serverUrl: string
  defaultServerUrl: string
  expanded: boolean
  busy: boolean
  message: string | null
  messageKind: 'success' | 'error' | 'info'
  disabled?: boolean
}>()

const emit = defineEmits<{
  (event: 'toggle'): void
  (event: 'test', url: string): void
  (event: 'save', url: string): void
  (event: 'reset'): void
}>()

const draft = ref(props.serverUrl)

watch(
  () => props.serverUrl,
  (value) => {
    draft.value = value
  },
)

function save(): void {
  emit('save', draft.value)
}
</script>

<template>
  <section class="server-settings">
    <button
      class="server-settings-toggle"
      type="button"
      :aria-expanded="expanded"
      :disabled="disabled"
      @click="$emit('toggle')"
    >
      服务器设置
    </button>

    <div v-if="expanded" class="server-settings-body">
      <p class="server-settings-current">
        当前：{{ serverUrl }}
        <span v-if="serverUrl === defaultServerUrl">（打包默认）</span>
      </p>
      <label class="field">
        <span>服务器地址</span>
        <input
          v-model="draft"
          type="url"
          inputmode="url"
          spellcheck="false"
          autocomplete="off"
          :disabled="busy || disabled"
          placeholder="https://class.qingyv.top:51443"
          @keydown.enter.prevent
        />
      </label>
      <p class="server-settings-hint">
        填写以 http:// 或 https:// 开头的服务端根地址，通常不要包含 /api。更改服务器会放弃当前配对会话并需要重新生成二维码。
      </p>
      <div class="server-settings-actions">
        <button
          class="secondary-button compact"
          type="button"
          :disabled="busy || disabled || !draft.trim()"
          @click="$emit('test', draft)"
        >
          {{ busy ? '正在连接…' : '测试连接' }}
        </button>
        <button
          class="primary-button compact"
          type="button"
          :disabled="busy || disabled || !draft.trim()"
          @click="save"
        >
          保存
        </button>
        <button
          class="text-button"
          type="button"
          :disabled="busy || disabled"
          @click="$emit('reset')"
        >
          恢复打包默认值
        </button>
      </div>
      <p
        v-if="message"
        class="server-settings-message"
        :class="`server-settings-${messageKind}`"
        role="status"
      >
        {{ message }}
      </p>
    </div>
  </section>
</template>
