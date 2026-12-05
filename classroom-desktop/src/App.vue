<script setup lang="ts">
import { localCacheStatusText } from '@/lib/local-cache'

const phase = '阶段 1 · 工程骨架'
const connectionState = '未连接'
</script>

<template>
  <div class="screen">
    <header class="bar">
      <div>
        <p class="eyebrow">Class Notice</p>
        <h1>班级信息教室端</h1>
      </div>
      <div class="bar-status">
        <span class="dot" aria-hidden="true" />
        <span>{{ connectionState }}</span>
      </div>
    </header>

    <main class="stage">
      <section class="notice-panel">
        <p class="label">设备状态</p>
        <h2>设备尚未配对</h2>
        <p>
          配对二维码、设备凭证、通知同步和离线展示将在阶段 3 接入。当前骨架不会显示二维码，也不会伪造离线通知。
        </p>
      </section>

      <section class="side">
        <h2>系统状态</h2>
        <dl>
          <div>
            <dt>在线状态</dt>
            <dd>未连接</dd>
          </div>
          <div>
            <dt>当前班级</dt>
            <dd>未绑定</dd>
          </div>
          <div>
            <dt>本地缓存</dt>
            <dd>{{ localCacheStatusText() }}</dd>
          </div>
        </dl>
      </section>
    </main>

    <footer class="footer">
      <span>{{ phase }}</span>
      <span>只读展示终端 · 不提供编辑功能</span>
    </footer>
  </div>
</template>
