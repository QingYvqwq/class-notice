<script setup lang="ts">
import Button from '@/components/ui/button/Button.vue'
import Modal from '@/components/ui/modal/Modal.vue'

withDefaults(
  defineProps<{
    open: boolean
    title: string
    message: string
    confirmLabel?: string
    danger?: boolean
    busy?: boolean
  }>(),
  { confirmLabel: '确认', danger: true, busy: false },
)

const emit = defineEmits<{ confirm: []; cancel: [] }>()
</script>

<template>
  <Modal :open="open" :title="title" width="sm" @close="emit('cancel')">
    <p class="text-sm leading-6 text-muted">{{ message }}</p>
    <div class="mt-5 flex justify-end gap-2">
      <Button variant="outline" type="button" :disabled="busy" @click="emit('cancel')">取消</Button>
      <Button :variant="danger ? 'danger' : 'default'" type="button" :disabled="busy" @click="emit('confirm')">
        {{ busy ? '处理中…' : confirmLabel }}
      </Button>
    </div>
  </Modal>
</template>
