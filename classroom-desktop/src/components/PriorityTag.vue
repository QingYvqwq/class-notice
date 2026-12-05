<script setup lang="ts">
import { computed } from 'vue'

import { PRIORITY_LABEL } from '@/lib/notification-logic'
import type { NotificationPriority } from '@/lib/types'

const props = defineProps<{
  priority: NotificationPriority
  size?: 'normal' | 'large'
}>()

const label = computed(() => PRIORITY_LABEL[props.priority])
</script>

<template>
  <span class="priority-tag" :class="[`priority-${priority}`, { large: size === 'large' }]">
    {{ label }}
  </span>
</template>
