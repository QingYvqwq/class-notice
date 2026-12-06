<script setup lang="ts">
import { computed } from 'vue'

import type { RoleAssignmentInput } from '@/lib/api'
import { ASSIGNABLE_ROLES, ROLE_DESCRIPTIONS, ROLE_LABELS, type AssignableRole } from '@/lib/format'
import type { Classroom, Scope } from '@/lib/types'

const props = withDefaults(
  defineProps<{
    classes: Classroom[]
    modelValue: RoleAssignmentInput[]
    disabled?: boolean
  }>(),
  { disabled: false },
)

const emit = defineEmits<{ 'update:modelValue': [value: RoleAssignmentInput[]] }>()

interface ScopeOption {
  key: string
  label: string
  scope: Scope
}

const schoolOptions = computed<ScopeOption[]>(() => {
  const seen = new Map<number, ScopeOption>()
  for (const item of props.classes) {
    if (seen.has(item.school_id)) continue
    seen.set(item.school_id, {
      key: `school:${item.school_id}`,
      label: `学校 #${item.school_id}`,
      scope: { scope_type: 'school', school_id: item.school_id, grade_id: null, class_id: null },
    })
  }
  return [...seen.values()]
})

const gradeOptions = computed<ScopeOption[]>(() => {
  const seen = new Map<string, ScopeOption>()
  for (const item of props.classes) {
    const key = `${item.school_id}:${item.grade_id}`
    if (seen.has(key)) continue
    seen.set(key, {
      key: `grade:${key}`,
      label: `年级 #${item.grade_id}（学校 #${item.school_id}）`,
      scope: {
        scope_type: 'grade',
        school_id: item.school_id,
        grade_id: item.grade_id,
        class_id: null,
      },
    })
  }
  return [...seen.values()]
})

const classOptions = computed<ScopeOption[]>(() =>
  props.classes.map((item) => ({
    key: `class:${item.id}`,
    label: `${item.name}（班级 #${item.id}）`,
    scope: { scope_type: 'class', school_id: null, grade_id: null, class_id: item.id },
  })),
)

function optionsFor(role: AssignableRole): ScopeOption[] {
  if (role === 'school_admin') return schoolOptions.value
  if (role === 'grade_admin') return gradeOptions.value
  return classOptions.value
}

function assignmentOf(role: string): RoleAssignmentInput | undefined {
  return props.modelValue.find((item) => item.role_code === role)
}

function isRoleSelected(role: AssignableRole): boolean {
  return assignmentOf(role) !== undefined
}

function scopeSelected(role: AssignableRole, scope: Scope): boolean {
  const assignment = assignmentOf(role)
  return Boolean(assignment?.scopes.some((item) => scopeKey(item) === scopeKey(scope)))
}

function scopeKey(scope: Scope): string {
  return `${scope.scope_type}:${scope.school_id ?? ''}:${scope.grade_id ?? ''}:${scope.class_id ?? ''}`
}

function update(next: RoleAssignmentInput[]): void {
  emit('update:modelValue', next)
}

function toggleRole(role: AssignableRole, checked: boolean): void {
  if (checked) {
    const first = optionsFor(role)[0]
    update([
      ...props.modelValue,
      { role_code: role, scopes: first ? [{ ...first.scope }] : [] },
    ])
    return
  }
  update(props.modelValue.filter((item) => item.role_code !== role))
}

function toggleScope(role: AssignableRole, option: ScopeOption, checked: boolean): void {
  update(
    props.modelValue.map((item) => {
      if (item.role_code !== role) return item
      if (checked) {
        if (item.scopes.some((scope) => scopeKey(scope) === scopeKey(option.scope))) return item
        return { ...item, scopes: [...item.scopes, { ...option.scope }] }
      }
      return {
        ...item,
        scopes: item.scopes.filter((scope) => scopeKey(scope) !== scopeKey(option.scope)),
      }
    }),
  )
}
</script>

<template>
  <div class="space-y-3">
    <div
      v-for="role in ASSIGNABLE_ROLES"
      :key="role"
      class="rounded-md border border-line px-3.5 py-3"
      :class="isRoleSelected(role) ? 'bg-slate-50/60' : 'bg-white'"
    >
      <label class="flex items-start gap-2.5">
        <input
          type="checkbox"
          class="mt-1 h-4 w-4 rounded border-line text-accent focus:ring-accent"
          :checked="isRoleSelected(role)"
          :disabled="disabled"
          @change="toggleRole(role, ($event.target as HTMLInputElement).checked)"
        />
        <span>
          <span class="block text-sm font-medium text-ink">{{ ROLE_LABELS[role] }}</span>
          <span class="mt-0.5 block text-xs leading-5 text-muted">{{ ROLE_DESCRIPTIONS[role] }}</span>
        </span>
      </label>

      <div v-if="isRoleSelected(role)" class="mt-3 border-t border-line pl-6 pt-3">
        <p class="mb-2 text-xs font-medium text-muted">授权范围（至少选择一项）</p>
        <div v-if="optionsFor(role).length === 0" class="text-xs leading-5 text-amber-700">
          暂无可选范围：请先在系统中创建对应班级。
        </div>
        <div v-else class="grid gap-1.5 sm:grid-cols-2">
          <label
            v-for="option in optionsFor(role)"
            :key="option.key"
            class="flex items-center gap-2 text-sm text-ink"
          >
            <input
              type="checkbox"
              class="h-4 w-4 rounded border-line text-accent focus:ring-accent"
              :checked="scopeSelected(role, option.scope)"
              :disabled="disabled"
              @change="toggleScope(role, option, ($event.target as HTMLInputElement).checked)"
            />
            <span>{{ option.label }}</span>
          </label>
        </div>
        <p
          v-if="isRoleSelected(role) && assignmentOf(role)?.scopes.length === 0"
          class="mt-2 text-xs text-amber-700"
        >
          尚未选择范围，保存后该角色不会生效。
        </p>
      </div>
    </div>
    <p class="text-xs leading-5 text-muted">
      提交时以这里选择的角色与范围为准。服务端只允许分配以上四种角色，系统管理员角色不在此修改。
    </p>
  </div>
</template>
