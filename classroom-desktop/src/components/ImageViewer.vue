<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

import type { ViewerImage } from '@/composables/useClassroom'

const props = defineProps<{
  images: ViewerImage[]
  index: number
  title: string
  loading: boolean
  error: string | null
  canPrev: boolean
  canNext: boolean
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'prev'): void
  (event: 'next'): void
}>()

let previousOverflow = ''

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
    return
  }
  if (event.key === 'ArrowLeft') {
    event.preventDefault()
    if (props.canPrev) {
      emit('prev')
    }
    return
  }
  if (event.key === 'ArrowRight') {
    event.preventDefault()
    if (props.canNext) {
      emit('next')
    }
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  previousOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  document.body.style.overflow = previousOverflow
})
</script>

<template>
  <div
    class="overlay viewer-overlay"
    role="dialog"
    aria-modal="true"
    :aria-label="`图片查看器：${title}`"
    @click.self="$emit('close')"
  >
    <section class="viewer">
      <header class="viewer-head">
        <div>
          <p class="eyebrow">图片查看器</p>
          <h2>{{ title }}</h2>
        </div>
        <div class="viewer-head-actions">
          <span v-if="images.length > 0" class="viewer-counter">
            第 {{ index + 1 }} / {{ images.length }} 张
          </span>
          <button class="icon-button" type="button" aria-label="关闭图片查看器" @click="$emit('close')">
            ×
          </button>
        </div>
      </header>

      <div class="viewer-stage">
        <div v-if="loading" class="viewer-state" role="status">
          <span class="spinner" aria-hidden="true" />
          <p>正在接收图片…</p>
        </div>
        <template v-else-if="images.length > 0">
          <img
            class="viewer-image"
            :src="images[index].url"
            :alt="images[index].filename"
          />
        </template>
        <div v-else class="viewer-state error" role="alert">
          <p>{{ error ?? '没有可显示的图片' }}</p>
        </div>
      </div>

      <footer class="viewer-foot">
        <p v-if="error && images.length > 0" class="viewer-warning" role="status">{{ error }}</p>
        <p v-else-if="images.length > 0" class="viewer-filename">
          {{ images[index].filename }}
        </p>
        <span class="viewer-hint">使用 ← → 切换图片，Esc 关闭；不会锁定课堂或影响通知状态。</span>
        <div class="viewer-nav">
          <button class="secondary-button" type="button" :disabled="!canPrev" @click="$emit('prev')">
            上一张
          </button>
          <button class="secondary-button" type="button" :disabled="!canNext" @click="$emit('next')">
            下一张
          </button>
        </div>
      </footer>
    </section>
  </div>
</template>
