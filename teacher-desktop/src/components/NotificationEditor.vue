<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import type { NotificationCreateInput, NotificationUpdateInput } from '@/lib/api'
import { CATEGORY_LABEL, PRIORITY_LABEL } from '@/lib/notification-logic'
import {
  BUILT_IN_TEMPLATES,
  createCustomTemplate,
  loadCustomTemplates,
  saveCustomTemplates,
  type NotificationTemplate,
} from '@/lib/templates'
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

const customTemplates = ref<NotificationTemplate[]>(loadCustomTemplates())
const templateSelection = ref('')
const templateSaveOpen = ref(false)
const templateName = ref('')
const templateMessage = ref<string | null>(null)
const templateError = ref<string | null>(null)
const templates = computed(() => [...BUILT_IN_TEMPLATES, ...customTemplates.value])

function applyTemplate(event: Event): void {
  const select = event.target as HTMLSelectElement
  const template = templates.value.find((item) => item.id === select.value)
  templateSelection.value = ''
  if (!template) {
    return
  }
  title.value = template.title
  body.value = template.body
  category.value = template.category
  priority.value = template.priority
  templateMessage.value = `已应用模板：${template.name}`
  templateError.value = null
}

function openTemplateSave(): void {
  templateError.value = null
  templateMessage.value = null
  templateName.value = title.value.trim()
  templateSaveOpen.value = true
}

function saveCurrentTemplate(): void {
  templateError.value = null
  templateMessage.value = null
  if (!title.value.trim()) {
    templateError.value = '请先填写标题，再保存为模板'
    return
  }
  const template = createCustomTemplate({
    name: templateName.value,
    title: title.value,
    body: body.value,
    category: category.value,
    priority: priority.value,
  })
  if (!template) {
    templateError.value = '请输入模板名称'
    return
  }
  const next = [...customTemplates.value, template]
  if (!saveCustomTemplates(next)) {
    templateError.value = '保存模板失败，本机存储不可用'
    return
  }
  customTemplates.value = next
  templateSaveOpen.value = false
  templateName.value = ''
  templateMessage.value = `已保存模板：${template.name}`
}

function deleteTemplate(template: NotificationTemplate): void {
  const next = customTemplates.value.filter((item) => item.id !== template.id)
  if (!saveCustomTemplates(next)) {
    templateError.value = '删除模板失败，本机存储不可用'
    return
  }
  customTemplates.value = next
  templateMessage.value = `已删除模板：${template.name}`
}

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
  templateSelection.value = ''
  templateSaveOpen.value = false
  templateName.value = ''
  templateMessage.value = null
  templateError.value = null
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

      <section class="template-block">
        <div class="section-head">
          <h3>模板</h3>
          <span class="muted-text">系统预置 + 本机自定义</span>
        </div>
        <div class="template-row">
          <select
            :value="templateSelection"
            aria-label="选择通知模板"
            :disabled="busy"
            @change="applyTemplate"
          >
            <option value="">选择模板…</option>
            <optgroup label="系统预置">
              <option v-for="item in BUILT_IN_TEMPLATES" :key="item.id" :value="item.id">
                {{ item.name }}
              </option>
            </optgroup>
            <optgroup v-if="customTemplates.length > 0" label="我的模板">
              <option v-for="item in customTemplates" :key="item.id" :value="item.id">
                {{ item.name }}
              </option>
            </optgroup>
          </select>
          <button
            class="secondary-button compact"
            type="button"
            :disabled="busy"
            @click="openTemplateSave"
          >
            保存当前内容为模板
          </button>
        </div>

        <div v-if="templateSaveOpen" class="template-save">
          <input
            v-model="templateName"
            type="text"
            maxlength="60"
            placeholder="模板名称"
            :disabled="busy"
          />
          <button class="primary-button compact" type="button" :disabled="busy" @click="saveCurrentTemplate">
            保存
          </button>
          <button class="secondary-button compact" type="button" @click="templateSaveOpen = false">
            取消
          </button>
        </div>

        <div v-if="customTemplates.length > 0" class="template-chips">
          <span v-for="item in customTemplates" :key="item.id" class="template-chip">
            {{ item.name }}
            <button
              type="button"
              :aria-label="`删除模板 ${item.name}`"
              :disabled="busy"
              @click="deleteTemplate(item)"
            >
              ×
            </button>
          </span>
        </div>
        <p v-if="templateMessage" class="form-hint">{{ templateMessage }}</p>
        <p v-if="templateError" class="form-error" role="alert">{{ templateError }}</p>
      </section>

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
