<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import {
  getReadiness,
  listAllClasses,
  listAllTeachers,
  listDevices,
  listNotifications,
} from '@/lib/api'
import { errorMessage, formatDateTime } from '@/lib/format'
import type { HealthStatus } from '@/lib/types'

type HealthState = 'checking' | 'ok' | 'degraded' | 'error'

interface Count {
  value: number | null
  hasMore: boolean
}

const healthState = ref<HealthState>('checking')
const health = ref<HealthStatus | null>(null)
const healthError = ref('')
const loading = ref(true)
const failures = ref<string[]>([])

const teachers = ref<Count>({ value: null, hasMore: false })
const classes = ref<Count>({ value: null, hasMore: false })
const devices = ref<Count>({ value: null, hasMore: false })
const notifications = ref<Count>({ value: null, hasMore: false })

const healthLabel = computed(() => {
  if (healthState.value === 'ok') return '服务端正常'
  if (healthState.value === 'degraded') return '服务端降级'
  if (healthState.value === 'error') return '服务端异常'
  return '检查中'
})

const databaseLabel = computed(() => {
  const value = health.value?.checks?.database
  if (value === 'ok') return '正常'
  if (value === 'error') return '异常'
  return '—'
})

function countLabel(count: Count): string {
  if (count.value === null) return '—'
  return count.hasMore ? `${count.value}+` : String(count.value)
}

function failureText(reason: unknown, label: string): string {
  return `${label}：${errorMessage(reason)}`
}

async function load(): Promise<void> {
  loading.value = true
  failures.value = []
  healthState.value = 'checking'
  healthError.value = ''

  const [healthResult, teacherResult, classResult, deviceResult, notificationResult] =
    await Promise.allSettled([
      getReadiness(),
      listAllTeachers(),
      listAllClasses(),
      listDevices({ limit: 100 }),
      listNotifications({ limit: 100, include_revoked: true }),
    ])

  if (healthResult.status === 'fulfilled') {
    health.value = healthResult.value
    healthState.value =
      healthResult.value.status === 'ok'
        ? 'ok'
        : healthResult.value.status === 'degraded'
          ? 'degraded'
          : 'error'
  } else {
    healthState.value = 'error'
    healthError.value = errorMessage(healthResult.reason)
  }

  if (teacherResult.status === 'fulfilled') {
    teachers.value = { value: teacherResult.value.length, hasMore: false }
  } else {
    failures.value.push(failureText(teacherResult.reason, '教师账号'))
  }

  if (classResult.status === 'fulfilled') {
    classes.value = { value: classResult.value.length, hasMore: false }
  } else {
    failures.value.push(failureText(classResult.reason, '班级'))
  }

  if (deviceResult.status === 'fulfilled') {
    devices.value = {
      value: deviceResult.value.items.length,
      hasMore: deviceResult.value.page.has_more,
    }
  } else {
    failures.value.push(failureText(deviceResult.reason, '设备'))
  }

  if (notificationResult.status === 'fulfilled') {
    notifications.value = {
      value: notificationResult.value.items.length,
      hasMore: notificationResult.value.page.has_more,
    }
  } else {
    failures.value.push(failureText(notificationResult.reason, '通知'))
  }

  loading.value = false
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <PageHeader title="总览" description="管理端数据均来自服务端接口；加载失败时显示 —，不展示虚构统计。">
      <template #actions>
        <Button variant="outline" size="sm" type="button" :disabled="loading" @click="load">
          {{ loading ? '刷新中…' : '刷新' }}
        </Button>
      </template>
    </PageHeader>

    <div class="flex flex-wrap items-center gap-3">
      <StatusBadge
        :tone="healthState === 'ok' ? 'ok' : healthState === 'checking' ? 'neutral' : healthState === 'degraded' ? 'warning' : 'error'"
        :label="healthLabel"
      />
      <span v-if="health?.version" class="text-xs text-muted">服务端版本 {{ health.version }}</span>
      <span v-if="health?.time" class="text-xs text-muted">检查时间 {{ formatDateTime(health.time) }}</span>
    </div>

    <AlertBanner v-if="failures.length > 0" tone="warning" title="部分数据加载失败">
      <ul class="mt-1 list-disc space-y-0.5 pl-4">
        <li v-for="item in failures" :key="item">{{ item }}</li>
      </ul>
    </AlertBanner>

    <AlertBanner v-if="healthError" tone="error" title="健康检查失败">{{ healthError }}</AlertBanner>

    <section class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <div class="card p-4">
        <p class="text-xs font-medium uppercase tracking-wide text-muted">教师账号</p>
        <p class="mt-2 text-2xl font-semibold text-ink">{{ countLabel(teachers) }}</p>
        <RouterLink class="mt-3 inline-block text-sm text-accent hover:underline" to="/teachers">管理教师账号</RouterLink>
      </div>
      <div class="card p-4">
        <p class="text-xs font-medium uppercase tracking-wide text-muted">班级</p>
        <p class="mt-2 text-2xl font-semibold text-ink">{{ countLabel(classes) }}</p>
        <RouterLink class="mt-3 inline-block text-sm text-accent hover:underline" to="/classes">查看班级</RouterLink>
      </div>
      <div class="card p-4">
        <p class="text-xs font-medium uppercase tracking-wide text-muted">教室设备</p>
        <p class="mt-2 text-2xl font-semibold text-ink">{{ countLabel(devices) }}</p>
        <RouterLink class="mt-3 inline-block text-sm text-accent hover:underline" to="/devices">设备状态</RouterLink>
      </div>
      <div class="card p-4">
        <p class="text-xs font-medium uppercase tracking-wide text-muted">通知（含已撤销）</p>
        <p class="mt-2 text-2xl font-semibold text-ink">{{ countLabel(notifications) }}</p>
        <RouterLink class="mt-3 inline-block text-sm text-accent hover:underline" to="/notifications">查看通知</RouterLink>
      </div>
    </section>

    <section class="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <div class="card p-5">
        <h2 class="text-base font-semibold text-ink">常用操作</h2>
        <p class="mt-1 text-sm text-muted">按职责进入对应模块。所有变更请求由服务端校验权限与 CSRF。</p>
        <div class="mt-4 grid gap-2 sm:grid-cols-2">
          <RouterLink class="rounded-md border border-line px-3 py-2.5 text-sm text-ink hover:bg-slate-50" to="/teachers">
            创建教师并分配范围
          </RouterLink>
          <RouterLink class="rounded-md border border-line px-3 py-2.5 text-sm text-ink hover:bg-slate-50" to="/classes">
            设置班级班主任
          </RouterLink>
          <RouterLink class="rounded-md border border-line px-3 py-2.5 text-sm text-ink hover:bg-slate-50" to="/devices">
            处理设备重新配对
          </RouterLink>
          <RouterLink class="rounded-md border border-line px-3 py-2.5 text-sm text-ink hover:bg-slate-50" to="/audit">
            查询审计日志
          </RouterLink>
        </div>
      </div>

      <div class="card p-5">
        <h2 class="text-base font-semibold text-ink">运行信息</h2>
        <dl class="mt-3 space-y-2.5 text-sm">
          <div class="flex items-start justify-between gap-3">
            <dt class="text-muted">数据库</dt>
            <dd class="text-right font-medium text-ink">
              {{ databaseLabel }}
            </dd>
          </div>
          <div class="flex items-start justify-between gap-3">
            <dt class="text-muted">WebUI 会话期限</dt>
            <dd class="text-right text-ink">服务端试点配置（P03 待确认）</dd>
          </div>
          <div class="flex items-start justify-between gap-3">
            <dt class="text-muted">当前入口</dt>
            <dd class="text-right text-ink">IP HTTPS（自签名证书）</dd>
          </div>
        </dl>
        <p class="mt-4 border-t border-line pt-3 text-xs leading-5 text-muted">
          域名备案完成或改用受信任证书前，浏览器会持续提示证书警告。
        </p>
      </div>
    </section>
  </div>
</template>
