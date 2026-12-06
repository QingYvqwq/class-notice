<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

import RoleScopeEditor from '@/components/admin/RoleScopeEditor.vue'
import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import ConfirmDialog from '@/components/ui/confirm-dialog/ConfirmDialog.vue'
import Modal from '@/components/ui/modal/Modal.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import {
  createTeacher,
  listAllClasses,
  listTeachers,
  replaceTeacherRoles,
  resetTeacherPassword,
  revokeTeacherSessions,
  updateTeacher,
  type RoleAssignmentInput,
} from '@/lib/api'
import { formatDateTime, rolesSummary, USER_STATUS_LABELS, errorMessage } from '@/lib/format'
import type { Classroom, PageMeta, RoleAssignment, Scope, Teacher } from '@/lib/types'
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()

const items = ref<Teacher[]>([])
const page = ref<PageMeta>({ next_cursor: null, has_more: false })
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
const notice = ref('')

const search = ref('')
const statusFilter = ref<'' | 'active' | 'disabled'>('')
const classes = ref<Classroom[]>([])
const classesError = ref('')

const classNameById = computed(() => {
  const map = new Map<number, string>()
  for (const item of classes.value) map.set(item.id, item.name)
  return map
})

let searchTimer: ReturnType<typeof setTimeout> | null = null

function scheduleReload(): void {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    searchTimer = null
    void load(true)
  }, 300)
}

watch([search, statusFilter], scheduleReload)

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer)
})

async function load(reset = true): Promise<void> {
  if (reset) {
    loading.value = true
  } else {
    loadingMore.value = true
  }
  try {
    const result = await listTeachers({
      cursor: reset ? null : page.value.next_cursor,
      limit: 20,
      q: search.value.trim(),
      status: statusFilter.value,
    })
    items.value = reset ? result.items : [...items.value, ...result.items]
    page.value = result.page
    error.value = ''
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function loadClasses(): Promise<void> {
  try {
    classes.value = await listAllClasses()
    classesError.value = ''
  } catch (err) {
    classesError.value = errorMessage(err)
  }
}

onMounted(async () => {
  await Promise.all([load(true), loadClasses()])
})

function hasSystemAdminRole(teacher: Teacher): boolean {
  return teacher.roles.some((role) => role.role_code === 'system_admin')
}

function isSelf(teacher: Teacher): boolean {
  return session.user?.id === teacher.id
}

function roleEditBlockedReason(teacher: Teacher): string {
  if (hasSystemAdminRole(teacher)) {
    return '该账号包含系统管理员角色，界面不允许修改其角色，避免误移除管理权限。'
  }
  const unsupported = teacher.roles.some((role) =>
    role.scopes.some((scope) => !['school', 'grade', 'class'].includes(scope.scope_type)),
  )
  if (unsupported) {
    return '该账号存在当前界面不支持的范围类型（如全局范围），请通过服务端 API 处理。'
  }
  return ''
}

function statusTone(teacher: Teacher): 'ok' | 'neutral' {
  return teacher.status === 'active' ? 'ok' : 'neutral'
}

function scopeKey(scope: Scope): string {
  return `${scope.scope_type}:${scope.school_id ?? ''}:${scope.grade_id ?? ''}:${scope.class_id ?? ''}`
}

function normalizeRoles(roles: RoleAssignment[]): RoleAssignmentInput[] {
  return roles.map((role) => ({
    role_code: role.role_code,
    scopes: [...role.scopes].sort((a, b) => scopeKey(a).localeCompare(scopeKey(b))),
  }))
}

function rolesEqual(a: RoleAssignment[], b: RoleAssignment[]): boolean {
  return JSON.stringify(normalizeRoles(a)) === JSON.stringify(normalizeRoles(b))
}

// ---- Create ----
const createOpen = ref(false)
const createBusy = ref(false)
const createError = ref('')
const createForm = reactive({
  username: '',
  displayName: '',
  initialPassword: '',
})
const createRoles = ref<RoleAssignmentInput[]>([])

function openCreate(): void {
  createForm.username = ''
  createForm.displayName = ''
  createForm.initialPassword = ''
  createRoles.value = []
  createError.value = ''
  createOpen.value = true
}

async function submitCreate(): Promise<void> {
  createError.value = ''
  const username = createForm.username.trim()
  const displayName = createForm.displayName.trim()
  if (!/^[A-Za-z0-9_.-]{3,100}$/.test(username)) {
    createError.value = '用户名需为 3–100 位字母、数字、下划线、点或短横线。'
    return
  }
  if (!displayName) {
    createError.value = '请填写显示名称。'
    return
  }
  createBusy.value = true
  try {
    const created = await createTeacher({
      username,
      display_name: displayName,
      initial_password: createForm.initialPassword || null,
      role_assignments: createRoles.value,
    })
    createOpen.value = false
    notice.value = `教师 ${created.display_name}（${created.username}）已创建。`
    if (created.temporary_password) {
      showTemporaryPassword(created.username, created.temporary_password)
    }
    await load(true)
  } catch (err) {
    createError.value = errorMessage(err)
  } finally {
    createBusy.value = false
  }
}

// ---- Temporary password ----
const tempPassword = ref<{ username: string; password: string } | null>(null)
const copyState = ref<'idle' | 'copied' | 'failed'>('idle')

function showTemporaryPassword(username: string, password: string): void {
  copyState.value = 'idle'
  tempPassword.value = { username, password }
}

async function copyTemporaryPassword(): Promise<void> {
  if (!tempPassword.value) return
  try {
    await navigator.clipboard.writeText(tempPassword.value.password)
    copyState.value = 'copied'
  } catch {
    copyState.value = 'failed'
  }
}

// ---- Edit ----
const editing = ref<Teacher | null>(null)
const editDisplayName = ref('')
const editRoles = ref<RoleAssignmentInput[]>([])
const editBusy = ref(false)
const editError = ref('')

function openEdit(teacher: Teacher): void {
  editing.value = teacher
  editDisplayName.value = teacher.display_name
  editRoles.value = teacher.roles.map((role) => ({
    role_code: role.role_code,
    scopes: role.scopes.map((scope) => ({ ...scope })),
  }))
  editError.value = ''
}

async function submitEdit(): Promise<void> {
  const teacher = editing.value
  if (!teacher) return
  const displayName = editDisplayName.value.trim()
  if (!displayName) {
    editError.value = '显示名称不能为空。'
    return
  }

  const blocked = roleEditBlockedReason(teacher)
  const rolesChanged = !blocked && !rolesEqual(editRoles.value, teacher.roles)
  const displayChanged = displayName !== teacher.display_name
  if (!rolesChanged && !displayChanged) {
    editing.value = null
    return
  }

  editBusy.value = true
  editError.value = ''
  try {
    if (displayChanged) {
      await updateTeacher(teacher.id, { display_name: displayName })
    }
    if (rolesChanged) {
      await replaceTeacherRoles(teacher.id, editRoles.value)
    }
    editing.value = null
    notice.value = `教师 ${displayName}（${teacher.username}）已更新。`
    await load(true)
  } catch (err) {
    editError.value = errorMessage(err)
    await load(true)
  } finally {
    editBusy.value = false
  }
}

// ---- Confirmed actions ----
type PendingKind = 'reset' | 'sessions' | 'disable' | 'enable'
const pending = ref<{ kind: PendingKind; teacher: Teacher } | null>(null)
const pendingBusy = ref(false)

const pendingTitle = computed(() => {
  if (!pending.value) return ''
  const name = `${pending.value.teacher.display_name}（${pending.value.teacher.username}）`
  switch (pending.value.kind) {
    case 'reset':
      return `重置密码：${name}`
    case 'sessions':
      return `撤销会话：${name}`
    case 'disable':
      return `停用账号：${name}`
    default:
      return `启用账号：${name}`
  }
})

const pendingMessage = computed(() => {
  switch (pending.value?.kind) {
    case 'reset':
      return '服务端将生成一次性临时密码，并撤销该账号当前所有会话。临时密码只显示一次。'
    case 'sessions':
      return '该账号在所有客户端上的登录会话将被立即撤销，需要重新登录。'
    case 'disable':
      return '账号将被停用并撤销全部会话，该教师将无法登录或接收授权。'
    case 'enable':
      return '账号将恢复为正常状态，教师可使用现有密码重新登录。'
    default:
      return ''
  }
})

function requestAction(kind: PendingKind, teacher: Teacher): void {
  pending.value = { kind, teacher }
}

async function runPending(): Promise<void> {
  if (!pending.value) return
  const { kind, teacher } = pending.value
  pendingBusy.value = true
  try {
    if (kind === 'reset') {
      const result = await resetTeacherPassword(teacher.id)
      showTemporaryPassword(teacher.username, result.temporary_password)
      notice.value = `已重置 ${teacher.display_name} 的密码。`
    } else if (kind === 'sessions') {
      await revokeTeacherSessions(teacher.id)
      notice.value = `已撤销 ${teacher.display_name} 的全部会话。`
    } else {
      await updateTeacher(teacher.id, { status: kind === 'disable' ? 'disabled' : 'active' })
      notice.value = `${teacher.display_name} 已${kind === 'disable' ? '停用' : '启用'}。`
    }
    pending.value = null
    await load(true)
  } catch (err) {
    error.value = errorMessage(err)
    pending.value = null
  } finally {
    pendingBusy.value = false
  }
}
</script>

<template>
  <div class="space-y-5">
    <PageHeader title="教师账号" description="创建教师、分配角色与授权范围、重置密码和撤销会话。每个操作均写入服务端审计日志。">
      <template #actions>
        <Button type="button" @click="openCreate">新建教师</Button>
      </template>
    </PageHeader>

    <AlertBanner v-if="classesError" tone="warning" title="班级数据加载失败">
      {{ classesError }}。角色范围选项可能不完整。
    </AlertBanner>

    <AlertBanner v-if="error" tone="error">{{ error }}</AlertBanner>
    <AlertBanner v-if="notice" tone="success">{{ notice }}</AlertBanner>

    <div class="flex flex-wrap items-end gap-3">
      <label class="block w-full max-w-xs">
        <span class="field-label">搜索</span>
        <input v-model="search" class="field-input" type="search" placeholder="用户名或显示名称" />
      </label>
      <label class="block w-40">
        <span class="field-label">状态</span>
        <select v-model="statusFilter" class="field-input">
          <option value="">全部</option>
          <option value="active">正常</option>
          <option value="disabled">已停用</option>
        </select>
      </label>
    </div>

    <div class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[860px] border-collapse">
          <thead class="bg-slate-50">
            <tr>
              <th class="th">账号</th>
              <th class="th">角色与范围</th>
              <th class="th">状态</th>
              <th class="th">最后登录</th>
              <th class="th">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="teacher in items" :key="teacher.id" class="table-row">
              <td class="td">
                <p class="font-medium text-ink">{{ teacher.display_name }}</p>
                <p class="mt-0.5 font-mono text-xs text-muted">{{ teacher.username }}</p>
                <p v-if="teacher.must_change_password" class="mt-1 text-xs text-amber-700">待修改初始密码</p>
              </td>
              <td class="td max-w-[320px]">
                <p class="text-sm leading-6 text-ink">
                  {{ rolesSummary(teacher.roles, classNameById) }}
                </p>
              </td>
              <td class="td">
                <StatusBadge :tone="statusTone(teacher)" :label="USER_STATUS_LABELS[teacher.status]" />
              </td>
              <td class="td whitespace-nowrap text-muted">{{ formatDateTime(teacher.last_login_at) }}</td>
              <td class="td">
                <div class="flex flex-wrap gap-1.5">
                  <Button variant="outline" size="sm" type="button" @click="openEdit(teacher)">编辑</Button>
                  <Button variant="ghost" size="sm" type="button" @click="requestAction('reset', teacher)">
                    重置密码
                  </Button>
                  <Button variant="ghost" size="sm" type="button" @click="requestAction('sessions', teacher)">
                    撤销会话
                  </Button>
                  <Button
                    v-if="!hasSystemAdminRole(teacher) && !isSelf(teacher)"
                    :variant="teacher.status === 'active' ? 'danger-outline' : 'outline'"
                    size="sm"
                    type="button"
                    @click="requestAction(teacher.status === 'active' ? 'disable' : 'enable', teacher)"
                  >
                    {{ teacher.status === 'active' ? '停用' : '启用' }}
                  </Button>
                </div>
              </td>
            </tr>
            <tr v-if="!loading && items.length === 0">
              <td class="td py-10 text-center text-muted" colspan="5">
                {{ search || statusFilter ? '没有匹配的教师账号。' : '暂无教师账号，点击“新建教师”创建第一个。' }}
              </td>
            </tr>
            <tr v-if="loading">
              <td class="td py-10 text-center text-muted" colspan="5">正在加载教师账号…</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="page.has_more" class="flex justify-center border-t border-line px-4 py-3">
        <Button variant="outline" size="sm" type="button" :disabled="loadingMore" @click="load(false)">
          {{ loadingMore ? '加载中…' : '加载更多' }}
        </Button>
      </div>
    </div>

    <Modal
      :open="createOpen"
      title="新建教师"
      description="创建后首次登录必须修改密码。留空初始密码时由服务端生成，且只显示一次。"
      width="lg"
      @close="createOpen = false"
    >
      <form class="space-y-4" @submit.prevent="submitCreate">
        <div class="grid gap-4 sm:grid-cols-2">
          <label class="block">
            <span class="field-label">用户名</span>
            <input v-model="createForm.username" class="field-input" type="text" autocomplete="off" placeholder="如 teacher.li" />
          </label>
          <label class="block">
            <span class="field-label">显示名称</span>
            <input v-model="createForm.displayName" class="field-input" type="text" placeholder="如 李老师" />
          </label>
        </div>
        <label class="block">
          <span class="field-label">初始密码（可选）</span>
          <input
            v-model="createForm.initialPassword"
            class="field-input"
            type="password"
            autocomplete="new-password"
            placeholder="留空则由服务端生成临时密码"
          />
        </label>

        <div>
          <p class="field-label">角色与授权范围</p>
          <RoleScopeEditor v-model="createRoles" :classes="classes" :disabled="createBusy" />
        </div>

        <AlertBanner v-if="createError" tone="error">{{ createError }}</AlertBanner>

        <div class="flex justify-end gap-2 border-t border-line pt-4">
          <Button variant="outline" type="button" :disabled="createBusy" @click="createOpen = false">取消</Button>
          <Button type="submit" :disabled="createBusy">{{ createBusy ? '创建中…' : '创建教师' }}</Button>
        </div>
      </form>
    </Modal>

    <Modal
      :open="editing !== null"
      :title="editing ? `编辑教师：${editing.display_name}` : '编辑教师'"
      width="lg"
      @close="editing = null"
    >
      <form v-if="editing" class="space-y-4" @submit.prevent="submitEdit">
        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <p class="field-label">用户名</p>
            <p class="font-mono text-sm text-ink">{{ editing.username }}</p>
          </div>
          <label class="block">
            <span class="field-label">显示名称</span>
            <input v-model="editDisplayName" class="field-input" type="text" />
          </label>
        </div>

        <div>
          <p class="field-label">角色与授权范围</p>
          <AlertBanner v-if="roleEditBlockedReason(editing)" tone="warning">
            {{ roleEditBlockedReason(editing) }}
          </AlertBanner>
          <p v-if="roleEditBlockedReason(editing)" class="mt-2 text-sm leading-6 text-ink">
            {{ rolesSummary(editing.roles, classNameById) }}
          </p>
          <RoleScopeEditor v-else v-model="editRoles" :classes="classes" :disabled="editBusy" />
        </div>

        <AlertBanner v-if="editError" tone="error">{{ editError }}</AlertBanner>

        <div class="flex justify-end gap-2 border-t border-line pt-4">
          <Button variant="outline" type="button" :disabled="editBusy" @click="editing = null">取消</Button>
          <Button type="submit" :disabled="editBusy">{{ editBusy ? '保存中…' : '保存修改' }}</Button>
        </div>
      </form>
    </Modal>

    <Modal
      :open="tempPassword !== null"
      title="临时密码（仅显示一次）"
      description="关闭后无法再次查看。请通过安全渠道交给教师，并要求其首次登录后立即修改。"
      width="sm"
      @close="tempPassword = null"
    >
      <div v-if="tempPassword" class="space-y-3">
        <div>
          <p class="text-xs text-muted">账号</p>
          <p class="font-mono text-sm text-ink">{{ tempPassword.username }}</p>
        </div>
        <div>
          <p class="text-xs text-muted">临时密码</p>
          <input class="field-input mt-1 font-mono" readonly :value="tempPassword.password" @focus="($event.target as HTMLInputElement).select()" />
        </div>
        <AlertBanner v-if="copyState === 'failed'" tone="warning">浏览器拒绝了剪贴板访问，请手动选择复制。</AlertBanner>
        <AlertBanner v-if="copyState === 'copied'" tone="success">已复制到剪贴板。</AlertBanner>
        <div class="flex justify-end gap-2 pt-1">
          <Button variant="outline" type="button" @click="tempPassword = null">关闭</Button>
          <Button type="button" @click="copyTemporaryPassword">复制密码</Button>
        </div>
      </div>
    </Modal>

    <ConfirmDialog
      :open="pending !== null"
      :title="pendingTitle"
      :message="pendingMessage"
      :busy="pendingBusy"
      :confirm-label="pending?.kind === 'enable' ? '启用' : '确认'"
      :danger="pending?.kind !== 'enable'"
      @cancel="pending = null"
      @confirm="runPending"
    />
  </div>
</template>
