<script setup lang="ts">
import { computed, ref } from 'vue'

import HistoryPanel from '@/components/HistoryPanel.vue'
import ImageViewer from '@/components/ImageViewer.vue'
import NoticeBoard from '@/components/NoticeBoard.vue'
import PairingScreen from '@/components/PairingScreen.vue'
import TeacherGrantDialog from '@/components/TeacherGrantDialog.vue'
import { useClassroom } from '@/composables/useClassroom'
import {
  formatClock,
  formatDateTimeFull,
  formatRelativeSync,
} from '@/lib/notification-logic'

const {
  phase,
  pairingError,
  syncError,
  serverUrl,
  packagedServerUrl,
  serverSettingsOpen,
  serverTestBusy,
  serverMessage,
  serverMessageKind,
  enrollment,
  qrDataUrl,
  enrollmentRemaining,
  classId,
  devicePublicId,
  mainNotification,
  secondaryNotifications,
  historyItems,
  hasCachedNotifications,
  cacheLabel,
  storageLabel,
  now,
  online,
  realtime,
  syncing,
  lastSyncAt,
  viewerOpen,
  viewerImages,
  viewerIndex,
  viewerTitle,
  viewerLoading,
  viewerError,
  mediaMessage,
  grantDialogOpen,
  grantCode,
  grantQrDataUrl,
  grantLoading,
  grantError,
  grantRemaining,
  viewerCanPrev,
  viewerCanNext,
  beginPairing,
  toggleServerSettings,
  testServerUrl,
  saveServerUrl,
  resetServerUrl,
  retrySync,
  openImages,
  closeViewer,
  previousImage,
  nextImage,
  openGrantDialog,
  closeGrantDialog,
  generateGrantCode,
} = useClassroom()

const historyOpen = ref(false)

const networkLabel = computed(() => (online.value ? '网络在线' : '网络离线'))
const realtimeLabel = computed(() => (realtime.value ? '实时已连接' : '实时重连中'))
const syncLabel = computed(() => {
  if (syncing.value) {
    return '正在同步'
  }
  if (syncError.value) {
    return '同步异常'
  }
  return formatRelativeSync(lastSyncAt.value, now.value)
})
const classLabel = computed(() =>
  classId.value != null ? `班级 #${classId.value}` : '未绑定班级',
)
const dateText = computed(() => formatDateTimeFull(now.value).split(' ')[0] ?? '')
const deviceShort = computed(() =>
  devicePublicId.value ? devicePublicId.value.slice(0, 8) : '—',
)
</script>

<template>
  <div v-if="phase === 'boot'" class="boot-screen">
    <span class="spinner" aria-hidden="true" />
    <h1>正在读取设备状态</h1>
    <p>检查设备凭证与本地缓存…</p>
  </div>

  <PairingScreen
    v-else-if="phase !== 'active'"
    :phase="phase"
    :qr-data-url="qrDataUrl"
    :enrollment="enrollment"
    :remaining-seconds="enrollmentRemaining"
    :error="pairingError"
    :storage-label="storageLabel"
    :cache-label="cacheLabel"
    :server-url="serverUrl"
    :default-server-url="packagedServerUrl"
    :server-settings-open="serverSettingsOpen"
    :server-test-busy="serverTestBusy"
    :server-message="serverMessage"
    :server-message-kind="serverMessageKind"
    @pair="beginPairing"
    @toggle-server-settings="toggleServerSettings"
    @test-server="testServerUrl"
    @save-server="saveServerUrl"
    @reset-server="resetServerUrl"
  />

  <div v-else class="screen">
    <header class="bar">
      <div class="brand">
        <p class="eyebrow">Class Notice</p>
        <h1>班级信息教室端</h1>
        <p class="class-line">{{ classLabel }}</p>
      </div>
      <div class="bar-right">
        <button class="secondary-button compact" type="button" @click="openGrantDialog">
          教师授权
        </button>
        <div class="clock">
          <strong>{{ formatClock(now) }}</strong>
          <span>{{ dateText }}</span>
        </div>
        <div class="status-group">
          <span class="status-pill" :class="online ? 'status-ok' : 'status-bad'">
            <span class="dot" aria-hidden="true" />
            {{ networkLabel }}
          </span>
          <span class="status-pill" :class="realtime ? 'status-ok' : 'status-warn'">
            <span class="dot" aria-hidden="true" />
            {{ realtimeLabel }}
          </span>
          <span class="status-pill" :class="syncError ? 'status-bad' : 'status-neutral'">
            {{ syncLabel }}
          </span>
        </div>
      </div>
    </header>

    <div v-if="!online" class="banner offline-banner" role="status">
      <strong>网络离线</strong>
      <span>正在展示本地缓存；每条通知不再额外提示过期，恢复网络后自动同步。</span>
    </div>
    <div v-else-if="syncError" class="banner warning-banner" role="alert">
      <strong>同步异常</strong>
      <span>{{ syncError }}</span>
      <button class="text-button" type="button" @click="retrySync">重新同步</button>
    </div>

    <main class="stage">
      <NoticeBoard
        :main="mainNotification"
        :secondary="secondaryNotifications"
        :now="now"
        :syncing="syncing"
        :sync-error="syncError"
        :has-cache="hasCachedNotifications"
        :media-message="mediaMessage"
        :online="online"
        @retry="retrySync"
        @open-history="historyOpen = true"
        @open-images="openImages($event, false)"
      />
    </main>

    <footer class="footer">
      <span>阶段 3 · 只读展示终端</span>
      <span>{{ cacheLabel }}</span>
      <span>凭证：{{ storageLabel }}</span>
      <span>设备 {{ deviceShort }}</span>
      <span class="footer-api">API {{ serverUrl }}</span>
    </footer>
  </div>

  <HistoryPanel
    v-if="phase === 'active' && historyOpen"
    :items="historyItems"
    @close="historyOpen = false"
    @open-images="openImages($event, false)"
  />

  <TeacherGrantDialog
    v-if="grantDialogOpen"
    :code="grantCode"
    :qr-data-url="grantQrDataUrl"
    :remaining-seconds="grantRemaining"
    :loading="grantLoading"
    :error="grantError"
    @close="closeGrantDialog"
    @refresh="generateGrantCode"
  />

  <ImageViewer
    v-if="viewerOpen"
    :images="viewerImages"
    :index="viewerIndex"
    :title="viewerTitle"
    :loading="viewerLoading"
    :error="viewerError"
    :can-prev="viewerCanPrev"
    :can-next="viewerCanNext"
    @close="closeViewer"
    @prev="previousImage"
    @next="nextImage"
  />
</template>
