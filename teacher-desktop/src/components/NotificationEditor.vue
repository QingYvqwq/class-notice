<script setup lang="ts">
import { ref, watch } from 'vue'

import type { NotificationCreateInput, NotificationUpdateInput } from '@/lib/api'
import { CATEGORY_LABEL, PRIORITY_LABEL } from '@/lib/notification-logic'
import type {
  ClassInfo,
  Notification,
  NotificationCategory,
  NotificationPriority,
} from '@/lib/types'

const props = defineProps<{
  mode: 'create' | 'edit'
  notification: Notification | null
  classes: ClassInfo[]
  defaultClassId: number | null
  busy: boolean
}>()

const emit = defineEmits<{
  (event: 'create', payload: NotificationCreateInput): void
  (event: 'update', payload: NotificationUpdateInput): void
  (event: 'cancel'): void
}>()

const classId = ref<number | null>(null)
const title = ref('')
const body = ref('')
const category = ref<NotificationCategory>('homework')
const priority = ref<NotificationPriority>('normal')
const changeSummary = ref('')
const localError = ref<string | null>(null)

function reset(): void {
  const notification = props.notification
  if (props.mode === 'edit' && notification) {
    classId.value = notification.class_id
    title.value = notification.title
    body.value = notification.body
    category.value = notification.category
    priority.value = notification.priority
    changeSummary.value = ''
  } else {
    classId.value =
      props.defaultClassId ??
      props.classes[0]?.id ??
      null
    title.value = ''
    body.value = ''
    category.value = 'homework'
    priority.value = 'normal'
    changeSummary.value = ''
  }
  localError.value = null
}

watch(
  () => [props.mode, props.notification?.id, props.notification?.version, props.defaultClassId],
  reset,
  { immediate: true },
)

function submit(): void {
  localError.value = null
  const trimmedTitle = title.value.trim()
  const trimmedBody = body.value.trim()
  if (!trimmedTitle) {
    localError.value = '请输入通知标题'
    return
  }
  if (trimmedTitle.length > 200) {
    localError.value = '标题不能超过 200 个字符'
    return
  }
  if (!trimmedBody) {
    localError.value = '请输入通知正文'
    return
  }
  if (props.mode === 'create') {
    if (classId.value == null) {
      localError.value = '请选择接收通知的班级'
      return
    }
    emit('create', {
      class_id: classId.value,
      title: trimmedTitle,
      body: trimmedBody,
      category: category.value,
      priority: priority.value,
    })
    return
  }
  emit('update', {
    title: trimmedTitle,
    body: trimmedBody,
    category: category.value,
    priority: priority.value,
    change_summary: changeSummary.value.trim() || undefined,
  })
}
</script>

<template>
  <section class="work-panel editor-panel">
    <header class="work-head">
      <div>
        <p class="eyebrow">{{ mode === 'create' ? '新通知' : `编辑版本 ${notification?.version ?? ''}` }}</p>
        <h2>{{ mode === 'create' ? '撰写通知' : '修改通知' }}</h2>
      </div>
      <button class="text-button" type="button" :disabled="busy" @click="$emit('cancel')">
        取消
      </button>
    </header>

    <form class="editor-form" @submit.prevent="submit">
      <label v-if="mode === 'create'" class="field">
        <span>接收班级</span>
        <select v-model.number="classId" :disabled="busy">
          <option :value="null" disabled>请选择班级</option>
          <option v-for="item in classes" :key="item.id" :value="item.id">
            {{ item.name }}
          </option>
        </select>
      </label>
      <div v-else class="fixed-class">
        接收班级：{{ classes.find((item) => item.id === notification?.class_id)?.name ?? `班级 #${notification?.class_id}` }}
      </div>

      <label class="field">
        <span>标题</span>
        <input v-model="title" type="text" maxlength="200" :disabled="busy" />
        <small>{{ title.length }}/200</small>
      </label>

      <label class="field">
        <span>正文</span>
        <textarea v-model="body" rows="9" :disabled="busy" />
      </label>

      <div class="field-row">
        <label class="field">
          <span>分类</span>
          <select v-model="category" :disabled="busy">
            <option v-for="(label, value) in CATEGORY_LABEL" :key="value" :value="value">
              {{ label }}
            </option>
          </select>
        </label>
        <label class="field">
          <span>优先级</span>
          <select v-model="priority" :disabled="busy">
            <option v-for="(label, value) in PRIORITY_LABEL" :key="value" :value="value">
              {{ label }}
            </option>
          </select>
        </label>
      </div>

      <p class="policy-note">
        {{ PRIORITY_LABEL[priority] }}通知的展示时长和默认有效期由服务端确定；自定义最大有效期仍为 PENDING，本阶段不提供。
      </p>

      <label v-if="mode === 'edit'" class="field">
        <span>修改说明（可选）</span>
        <input
          v-model="changeSummary"
          type="text"
          maxlength="500"
          :disabled="busy"
          placeholder="例如：调整集合时间"
        />
      </label>

      <p v-if="mode === 'edit'" class="form-hint">
        保存会递增版本。新版本不会继承旧版本图片，需要重新上传。
      </p>
      <p v-if="localError" class="form-error" role="alert">{{ localError }}</p>

      <div class="editor-actions">
        <button class="primary-button" type="submit" :disabled="busy">
          {{ busy ? '正在保存…' : mode === 'create' ? '保存草稿' : '保存新版本' }}
        </button>
        <button class="secondary-button" type="button" :disabled="busy" @click="$emit('cancel')">
          取消
        </button>
      </div>
    </form>
  </section>
</template>
