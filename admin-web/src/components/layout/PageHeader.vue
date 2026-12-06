<script setup lang="ts">
defineProps<{
  title: string
  description?: string
}>()
</script>

<template>
  <header class="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
    <div>
      <h1 class="text-xl font-semibold text-ink">{{ title }}</h1>
      <p v-if="description" class="mt-1.5 max-w-2xl text-sm leading-6 text-muted">{{ description }}</p>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <slot name="actions" />
    </div>
  </header>
</template>
