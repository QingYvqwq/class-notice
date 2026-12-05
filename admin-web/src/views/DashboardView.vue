<script setup lang="ts">
import { onMounted, ref } from 'vue'

import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { getReadiness } from '@/lib/api'

type HealthState = 'checking' | 'ok' | 'degraded' | 'error'

const healthState = ref<HealthState>('checking')
const healthDetail = ref('正在检查服务端')
const healthVersion = ref('')

onMounted(async () => {
  try {
    const health = await getReadiness()
    healthState.value = health.status === 'ok' ? 'ok' : health.status === 'degraded' ? 'degraded' : 'error'
    healthDetail.value = health.status === 'ok' ? '数据库与进程正常' : '服务端状态异常'
    healthVersion.value = health.version ?? ''
  } catch (error) {
    healthState.value = 'error'
    healthDetail.value = error instanceof Error ? error.message : '无法连接服务端'
  }
})

const modules = [
  { name: '教师账号', description: '账号、角色和授权范围管理', status: '阶段 2' },
  { name: '班级与设备', description: '班级负责人、设备绑定与授权', status: '阶段 2' },
  { name: '通知管理', description: '通知、版本、撤销和审计查询', status: '阶段 2' },
  { name: '系统运维', description: '服务状态、备份状态和数据导出', status: '阶段 2/6' },
]
</script>

<template>
  <div class="min-h-screen bg-paper">
    <main class="mx-auto max-w-6xl px-5 py-8 sm:px-8">
      <div class="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-6">
        <div>
          <p class="text-xs font-semibold uppercase tracking-[0.18em] text-muted">管理端 / V1</p>
          <h1 class="mt-2 text-2xl font-semibold text-ink">班级信息管理</h1>
          <p class="mt-2 max-w-xl text-sm leading-6 text-muted">
            当前为阶段 1 工程骨架。业务模块尚未接入，页面只展示真实服务端状态和空状态。
          </p>
        </div>
        <StatusBadge
          :tone="healthState === 'ok' ? 'ok' : healthState === 'checking' ? 'neutral' : 'error'"
          :label="healthState === 'ok' ? '服务端正常' : healthState === 'checking' ? '检查中' : '服务端异常'"
        />
      </div>

      <section class="mt-6 grid gap-4 md:grid-cols-[minmax(0,1.5fr)_minmax(260px,1fr)]">
        <div class="rounded-lg border border-line bg-white p-5">
          <h2 class="text-base font-semibold text-ink">下一步</h2>
          <p class="mt-2 text-sm leading-6 text-muted">
            阶段 2 将接入账号、角色、范围、会话、设备绑定、通知生命周期和审计。阶段 1 不展示虚构的统计数据。
          </p>
          <div class="mt-5 flex flex-wrap gap-2">
            <RouterLink
              class="inline-flex h-9 items-center rounded-md border border-line px-3 text-sm font-medium text-ink hover:bg-slate-50"
              to="/login"
            >
              查看登录页
            </RouterLink>
          </div>
        </div>
        <div class="rounded-lg border border-line bg-white p-5">
          <h2 class="text-base font-semibold text-ink">运行状态</h2>
          <p class="mt-2 text-sm text-muted">{{ healthDetail }}</p>
          <p v-if="healthVersion" class="mt-1 text-xs text-muted">服务端版本 {{ healthVersion }}</p>
        </div>
      </section>

      <section class="mt-8">
        <div class="flex items-end justify-between">
          <div>
            <h2 class="text-base font-semibold text-ink">模块</h2>
            <p class="mt-1 text-sm text-muted">尚未接入的模块明确标注计划阶段，不伪造数据。</p>
          </div>
        </div>
        <div class="mt-4 divide-y divide-line rounded-lg border border-line bg-white">
          <div v-for="item in modules" :key="item.name" class="flex items-center justify-between gap-4 px-5 py-4">
            <div>
              <p class="text-sm font-medium text-ink">{{ item.name }}</p>
              <p class="mt-0.5 text-sm text-muted">{{ item.description }}</p>
            </div>
            <span class="shrink-0 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600">
              {{ item.status }}
            </span>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>
