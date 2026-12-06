<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import Modal from '@/components/ui/modal/Modal.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { assignHomeroom, listAllClasses, listAllTeachers } from '@/lib/api'
import { errorMessage, USER_STATUS_LABELS } from '@/lib/format'
import type { Classroom, Teacher } from '@/lib/types'

const classes = ref<Classroom[]>([])
const teachers = ref<Teacher[]>([])
const loading = ref(true)
const error = ref('')
const notice = ref('')

const teacherNameById = computed(() => {
  const map = new Map<number, string>()
  for (const teacher of teachers.value) {
    map.set(teacher.id, `${teacher.display_name}（${teacher.username}）`)
  }
  return map
})

const editing = ref<Classroom | null>(null)
const selectedTeacherId = ref('')
const saveBusy = ref(false)
const saveError = ref('')

const teacherOptions = computed(() => {
  const options = teachers.value
    .filter((teacher) => teacher.status === 'active')
    .map((teacher) => ({
      id: teacher.id,
      label: `${teacher.display_name}（${teacher.username}）`,
    }))
  const currentId = editing.value?.homeroom_teacher_id
  if (currentId != null && !options.some((option) => option.id === currentId)) {
    const current = teachers.value.find((teacher) => teacher.id === currentId)
    if (current) {
      options.unshift({
        id: current.id,
        label: `${current.display_name}（${current.username}，已停用）`,
      })
    }
  }
  return options
})

async function load(): Promise<void> {
  loading.value = true
  const [classResult, teacherResult] = await Promise.allSettled([
    listAllClasses(),
    listAllTeachers(),
  ])
  const failures: string[] = []

  if (classResult.status === 'fulfilled') {
    classes.value = classResult.value
  } else {
    failures.push(`班级：${errorMessage(classResult.reason)}`)
  }
  if (teacherResult.status === 'fulfilled') {
    teachers.value = teacherResult.value
  } else {
    failures.push(`教师：${errorMessage(teacherResult.reason)}`)
  }

  error.value = failures.join('；')
  loading.value = false
}

onMounted(load)

function openAssign(item: Classroom): void {
  editing.value = item
  selectedTeacherId.value = item.homeroom_teacher_id != null ? String(item.homeroom_teacher_id) : ''
  saveError.value = ''
}

async function saveAssign(): Promise<void> {
  if (!editing.value) return
  saveBusy.value = true
  saveError.value = ''
  try {
    const teacherId = selectedTeacherId.value ? Number(selectedTeacherId.value) : null
    const updated = await assignHomeroom(editing.value.id, teacherId)
    const index = classes.value.findIndex((item) => item.id === updated.id)
    if (index >= 0) classes.value[index] = updated
    notice.value = teacherId
      ? `班级「${updated.name}」的班主任已更新。`
      : `班级「${updated.name}」的班主任已取消。`
    editing.value = null
  } catch (err) {
    saveError.value = errorMessage(err)
  } finally {
    saveBusy.value = false
  }
}
</script>

<template>
  <div class="space-y-5">
    <PageHeader title="班级" description="查看班级信息并设置当前班主任。班主任身份会让教师获得该班级的访问权限，用于首次绑定教室设备。">
      <template #actions>
        <Button variant="outline" type="button" :disabled="loading" @click="load">
          {{ loading ? '刷新中…' : '刷新' }}
        </Button>
      </template>
    </PageHeader>

    <AlertBanner v-if="error" tone="error">{{ error }}</AlertBanner>
    <AlertBanner v-if="notice" tone="success">{{ notice }}</AlertBanner>

    <div class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[720px] border-collapse">
          <thead class="bg-slate-50">
            <tr>
              <th class="th">班级</th>
              <th class="th">学校 / 年级</th>
              <th class="th">当前班主任</th>
              <th class="th">状态</th>
              <th class="th">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in classes" :key="item.id" class="table-row">
              <td class="td">
                <p class="font-medium text-ink">{{ item.name }}</p>
                <p class="mt-0.5 text-xs text-muted">班级 #{{ item.id }}</p>
              </td>
              <td class="td whitespace-nowrap text-muted">
                学校 #{{ item.school_id }} · 年级 #{{ item.grade_id }}
              </td>
              <td class="td">
                <span v-if="item.homeroom_teacher_id" class="text-sm text-ink">
                  {{ teacherNameById.get(item.homeroom_teacher_id) ?? `教师 #${item.homeroom_teacher_id}` }}
                </span>
                <span v-else class="text-sm text-muted">未设置</span>
              </td>
              <td class="td">
                <StatusBadge :tone="item.status === 'active' ? 'ok' : 'neutral'" :label="USER_STATUS_LABELS[item.status]" />
              </td>
              <td class="td">
                <Button variant="outline" size="sm" type="button" @click="openAssign(item)">设置班主任</Button>
              </td>
            </tr>
            <tr v-if="loading">
              <td class="td py-10 text-center text-muted" colspan="5">正在加载班级…</td>
            </tr>
            <tr v-else-if="classes.length === 0">
              <td class="td py-10 text-center text-muted" colspan="5">暂无班级数据。</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <Modal
      :open="editing !== null"
      :title="editing ? `设置班主任：${editing.name}` : '设置班主任'"
      description="班主任可访问该班级并执行教室设备首次绑定。留空表示取消班主任。"
      width="sm"
      @close="editing = null"
    >
      <form v-if="editing" class="space-y-4" @submit.prevent="saveAssign">
        <label class="block">
          <span class="field-label">班主任</span>
          <select v-model="selectedTeacherId" class="field-input">
            <option value="">未设置（取消班主任）</option>
            <option v-for="option in teacherOptions" :key="option.id" :value="String(option.id)">
              {{ option.label }}
            </option>
          </select>
        </label>
        <p class="text-xs leading-5 text-muted">
          仅可选择状态正常的教师。若原班主任已停用，会保留在选项中以便取消。
        </p>

        <AlertBanner v-if="saveError" tone="error">{{ saveError }}</AlertBanner>

        <div class="flex justify-end gap-2 border-t border-line pt-4">
          <Button variant="outline" type="button" :disabled="saveBusy" @click="editing = null">取消</Button>
          <Button type="submit" :disabled="saveBusy">{{ saveBusy ? '保存中…' : '保存' }}</Button>
        </div>
      </form>
    </Modal>
  </div>
</template>
