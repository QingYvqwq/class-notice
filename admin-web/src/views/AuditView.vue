<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import AlertBanner from '@/components/ui/alert-banner/AlertBanner.vue'
import Button from '@/components/ui/button/Button.vue'
import PageHeader from '@/components/layout/PageHeader.vue'
import StatusBadge from '@/components/ui/status-badge/StatusBadge.vue'
import { listAllTeachers, listAuditLogs } from '@/lib/api'
import { errorMessage, formatDateTime } from '@/lib/format'
import type { AuditLog, PageMeta, Teacher } from '@/lib/types'

const items = ref<AuditLog[]>([])
const page = ref<PageMeta>({ next_cursor: null, has_more: false })
const teachers = ref<Teacher[]>([])
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')

const actionFilter = ref('')
const actorFilter = ref('')

const actorNameById = computed(() => {
  const map = new Map<number, string>()
  for (const teacher of teachers.value) map.set(teacher.id, teacher.display_name)
  return map
})

function actorLabel(entry: AuditLog): string {
  if (entry.actor_type === 'user' && entry.actor_id != null) {
    const name = actorNameById.value.get(entry.actor_id)
    return name ? `${name}（#${entry.actor_id}）` : `用户 #${entry.actor_id}`
  }
  return entry.actor_type
}

function resultTone(result: string): 'ok' | 'error' | 'neutral' {
  if (result === 'success') return 'ok'
  if (result === 'failure' || result === 'denied') return 'error'
  return 'neutral'
}

function resultLabel(result: string): string {
  if (result === 'success') return '成功'
  if (result === 'failure') return '失败'
  if (result === 'denied') return '拒绝'
  return result
}

async function load(reset = true): Promise<void> {
  if (reset) {
    loading.value = true
  } else {
    loadingMore.value = true
  }
  const actorText = actorFilter.value.trim()
  try {
    const result = await listAuditLogs({
      cursor: reset ? null : page.value.next_cursor,
      limit: 50,
      action: actionFilter.value.trim(),
      actor_id: /^\d+$/.test(actorText) ? Number(actorText) : null,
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

function search(): void {
  if (actorFilter.value.trim() && !/^\d+$/.test(actorFilter.value.trim())) {
    error.value = '操作人 ID 必须是数字。'
    return
  }
  void load(true)
}

onMounted(async () => {
  const [, teacherResult] = await Promise.allSettled([load(true), listAllTeachers()])
  if (teacherResult.status === 'fulfilled') {
    teachers.value = teacherResult.value
  }
})
</script>

<template>
  <div class="space-y-5">
    <PageHeader
      title="审计日志"
      description="按操作类型或操作人筛选服务端审计记录。日志由服务端写入，管理端不提供修改或删除。"
    >
      <template #actions>
        <Button variant="outline" type="button" :disabled="loading" @click="load(true)">
          {{ loading ? '刷新中…' : '刷新' }}
        </Button>
      </template>
    </PageHeader>

    <AlertBanner v-if="error" tone="error">{{ error }}</AlertBanner>

    <form class="flex flex-wrap items-end gap-3" @submit.prevent="search">
      <label class="block w-56">
        <span class="field-label">操作类型（精确匹配）</span>
        <input v-model="actionFilter" class="field-input font-mono text-xs" type="text" placeholder="如 auth.login" />
      </label>
      <label class="block w-40">
        <span class="field-label">操作人 ID</span>
        <input v-model="actorFilter" class="field-input" type="text" inputmode="numeric" placeholder="可选" />
      </label>
      <Button type="submit" :disabled="loading">筛选</Button>
    </form>

    <div class="card overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[860px] border-collapse">
          <thead class="bg-slate-50">
            <tr>
              <th class="th">时间</th>
              <th class="th">操作</th>
              <th class="th">操作人</th>
              <th class="th">目标</th>
              <th class="th">结果</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="entry in items" :key="entry.id" class="table-row">
              <td class="td whitespace-nowrap text-muted">{{ formatDateTime(entry.created_at) }}</td>
              <td class="td font-mono text-xs text-ink">{{ entry.action }}</td>
              <td class="td">{{ actorLabel(entry) }}</td>
              <td class="td text-xs text-muted">
                {{ entry.target_type }}<span v-if="entry.target_id != null"> #{{ entry.target_id }}</span>
              </td>
              <td class="td">
                <StatusBadge :tone="resultTone(entry.result)" :label="resultLabel(entry.result)" />
              </td>
            </tr>
            <tr v-if="loading">
              <td class="td py-10 text-center text-muted" colspan="5">正在加载审计日志…</td>
            </tr>
            <tr v-else-if="items.length === 0">
              <td class="td py-10 text-center text-muted" colspan="5">没有匹配的审计记录。</td>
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
  </div>
</template>
