<script setup lang="ts">
withDefaults(
  defineProps<{
    tone?: 'error' | 'success' | 'info' | 'warning'
    title?: string
  }>(),
  { tone: 'info', title: '' },
)

const tones: Record<string, string> = {
  error: 'border-red-200 bg-red-50 text-red-800',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
  info: 'border-slate-200 bg-slate-50 text-slate-700',
}
</script>

<template>
  <div class="rounded-md border px-3.5 py-2.5 text-sm leading-6" :class="tones[tone]" role="status">
    <p v-if="title" class="font-medium">{{ title }}</p>
    <slot />
  </div>
</template>
