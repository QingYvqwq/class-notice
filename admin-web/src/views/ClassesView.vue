<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import Modal from '@/components/ui/modal/Modal.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import {
  assignHomeroom,
  createClass,
  getOrganization,
  listAllClasses,
  listAllTeachers,
} from '@/lib/api'
import { errorMessage, USER_STATUS_LABELS } from '@/lib/format'
import type { Classroom, Organization, Teacher } from '@/lib/types'

const classes = ref<Classroom[]>([])
const teachers = ref<Teacher[]>([])
const organization = ref<Organization>({ schools: [] })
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
  const [classResult, teacherResult, organizationResult] = await Promise.allSettled([
    listAllClasses(),
    listAllTeachers(),
    getOrganization(),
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
  if (organizationResult.status === 'fulfilled') {
    organization.value = organizationResult.value
  } else {
    failures.push(`学校/年级：${errorMessage(organizationResult.reason)}`)
  }

  error.value = failures.join('；')
  loading.value = false
}

onMounted(load)

function schoolLabel(schoolId: number): string {
  const school = organization.value.schools.find((item) => item.id === schoolId)
  return school ? school.name : `学校 #${schoolId}`
}

function gradeLabel(schoolId: number, gradeId: number): string {
  const school = organization.value.schools.find((item) => item.id === schoolId)
  const grade = school?.grades.find((item) => item.id === gradeId)
  return grade ? grade.name : `年级 #${gradeId}`
}

// ---- Create class ----
const createOpen = ref(false)
const createBusy = ref(false)
const createError = ref('')
const createForm = reactive({
  name: '',
  schoolId: '',
  gradeId: '',
  homeroomTeacherId: '',
})

const createGradeOptions = computed(() => {
  const school = organization.value.schools.find((item) => String(item.id) === createForm.schoolId)
  return school?.grades ?? []
})

function openCreate(): void {
  const firstSchool = organization.value.schools[0]
  createForm.name = ''
  createForm.schoolId = firstSchool ? String(firstSchool.id) : ''
  createForm.gradeId = firstSchool?.grades[0] ? String(firstSchool.grades[0].id) : ''
  createForm.homeroomTeacherId = ''
  createError.value = ''
  createOpen.value = true
}

function onCreateSchoolChange(): void {
  const firstGrade = createGradeOptions.value[0]
  createForm.gradeId = firstGrade ? String(firstGrade.id) : ''
}

async function submitCreate(): Promise<void> {
  createError.value = ''
  const name = createForm.name.trim()
  if (!name) {
    createError.value = '请填写班级名称。'
    return
  }
  if (!createForm.schoolId || !createForm.gradeId) {
    createError.value = '请选择学校和年级。'
    return
  }
  createBusy.value = true
  try {
    const created = await createClass({
      name,
      school_id: Number(createForm.schoolId),
      grade_id: Number(createForm.gradeId),
      homeroom_teacher_id: createForm.homeroomTeacherId
        ? Number(createForm.homeroomTeacherId)
        : null,
    })
    classes.value = [...classes.value, created].sort((left, right) =>
      left.name.localeCompare(right.name, 'zh-CN'),
    )
    notice.value = `班级「${created.name}」已创建。`
    createOpen.value = false
  } catch (err) {
    createError.value = errorMessage(err)
  } finally {
    createBusy.value = false
  }
}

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
        <Button type="button" :disabled="loading" @click="openCreate">新建班级</Button>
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
                {{ schoolLabel(item.school_id) }} · {{ gradeLabel(item.school_id, item.grade_id) }}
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

    <Modal
      :open="createOpen"
      title="新建班级"
      description="班级创建后，可在教师账号中创建班主任并绑定范围，或在此直接指定当前班主任。"
      width="md"
      @close="createOpen = false"
    >
      <form class="space-y-4" @submit.prevent="submitCreate">
        <label class="block">
          <span class="field-label">班级名称</span>
          <input v-model="createForm.name" class="field-input" type="text" maxlength="100" placeholder="如 高一(2)班" />
        </label>
        <div class="grid gap-4 sm:grid-cols-2">
          <label class="block">
            <span class="field-label">学校</span>
            <select
              v-model="createForm.schoolId"
              class="field-input"
              :disabled="organization.schools.length === 0"
              @change="onCreateSchoolChange"
            >
              <option v-if="organization.schools.length === 0" value="">没有可用学校</option>
              <option v-for="school in organization.schools" :key="school.id" :value="String(school.id)">
                {{ school.name }}
              </option>
            </select>
          </label>
          <label class="block">
            <span class="field-label">年级</span>
            <select v-model="createForm.gradeId" class="field-input" :disabled="createGradeOptions.length === 0">
              <option v-if="createGradeOptions.length === 0" value="">没有可用年级</option>
              <option v-for="grade in createGradeOptions" :key="grade.id" :value="String(grade.id)">
                {{ grade.name }}
              </option>
            </select>
          </label>
        </div>
        <label class="block">
          <span class="field-label">班主任（可选）</span>
          <select v-model="createForm.homeroomTeacherId" class="field-input">
            <option value="">创建后再设置</option>
            <option v-for="option in teacherOptions" :key="option.id" :value="String(option.id)">
              {{ option.label }}
            </option>
          </select>
        </label>
        <p class="text-xs leading-5 text-muted">
          只有当前班主任可以扫描教室端二维码完成设备绑定。若学校/年级为空，请先初始化组织数据。
        </p>

        <AlertBanner v-if="createError" tone="error">{{ createError }}</AlertBanner>

        <div class="flex justify-end gap-2 border-t border-line pt-4">
          <Button variant="outline" type="button" :disabled="createBusy" @click="createOpen = false">取消</Button>
          <Button type="submit" :disabled="createBusy || organization.schools.length === 0">
            {{ createBusy ? '创建中…' : '创建班级' }}
          </Button>
        </div>
      </form>
    </Modal>
  </div>
</template>
