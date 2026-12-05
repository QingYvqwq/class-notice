<script setup lang="ts">
const phase = '阶段 1 · 工程骨架'
</script>

<template>
  <div class="app">
    <header class="topbar">
      <div>
        <p class="eyebrow">Class Notice</p>
        <h1>班级信息教师端</h1>
      </div>
      <span class="phase">{{ phase }}</span>
    </header>

    <main class="content">
      <section class="panel">
        <h2>登录尚未接入</h2>
        <p>
          教师账号、会话、通知发布和确认功能将在阶段 2～4 接入。本骨架不模拟登录成功，也不显示虚构的通知数据。
        </p>
        <button type="button" disabled>登录（阶段 2 接入）</button>
      </section>

      <section class="panel">
        <h2>当前状态</h2>
        <dl>
          <div>
            <dt>应用</dt>
            <dd>可启动</dd>
          </div>
          <div>
            <dt>后端连接</dt>
            <dd>未接入</dd>
          </div>
          <div>
            <dt>本地凭据</dt>
            <dd>阶段 2 接入 Windows 安全存储</dd>
          </div>
        </dl>
      </section>

      <section class="panel muted">
        <h2>下一步</h2>
        <p>阶段 2 完成服务端认证和账号权限后，再接入教师端登录与通知编辑。</p>
      </section>
    </main>
  </div>
</template>
