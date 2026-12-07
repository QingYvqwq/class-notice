// Browser acceptance smoke test for the deployed admin WebUI.
// Requires a Chromium-based browser (defaults to the installed Edge channel).
//
// Required environment:
//   ADMIN_PASSWORD       current admin password
//   ADMIN_WEB_URL        default https://113.207.105.205:51443
//   ADMIN_USERNAME       default admin
// Optional:
//   ADMIN_NEW_PASSWORD   if the account must change its password, use this value
//   SUMMARY_PATH         write a JSON summary to this file
//   SCREENSHOT_DIR       save screenshots here
import fs from 'node:fs'
import path from 'node:path'

import { chromium } from 'playwright-core'

const baseUrl = (process.env.ADMIN_WEB_URL ?? 'https://113.207.105.205:51443').replace(/\/$/, '')
const username = process.env.ADMIN_USERNAME ?? 'admin'
const password = process.env.ADMIN_PASSWORD
const newPassword = process.env.ADMIN_NEW_PASSWORD
const summaryPath = process.env.SUMMARY_PATH
const screenshotDir = process.env.SCREENSHOT_DIR

if (!password) {
  console.error('ADMIN_PASSWORD is required')
  process.exit(2)
}

const results = []
const consoleErrors = []
let passwordChanged = false

function record(name, ok, detail = '') {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ` - ${detail}` : ''}`)
}

function screenshot(name) {
  if (!screenshotDir) return null
  fs.mkdirSync(screenshotDir, { recursive: true })
  const file = path.join(screenshotDir, name)
  return file
}

const browser = await chromium.launch({ channel: 'msedge', headless: true })
const context = await browser.newContext({
  ignoreHTTPSErrors: true,
  viewport: { width: 1366, height: 900 },
})
const page = await context.newPage()
page.on('console', (message) => {
  if (message.type() !== 'error') return
  const text = message.text()
  const location = message.location()?.url ?? ''
  // The unauthenticated session probe and favicon are expected 401/404 noise.
  if (text.includes('/api/v1/auth/me') || location.includes('/api/v1/auth/me') || text.includes('favicon') || location.includes('favicon')) {
    return
  }
  consoleErrors.push(`${text} ${location}`.trim())
})
page.on('pageerror', (error) => consoleErrors.push(`pageerror: ${error.message}`))

try {
  await page.goto(`${baseUrl}/`, { waitUntil: 'domcontentloaded' })
  await page.waitForLoadState('networkidle')
  record('站点可访问', (await page.title()).includes('班级信息管理'), page.url())

  if (screenshotDir) await page.screenshot({ path: screenshot('login.png'), fullPage: true })

  record('登录页显示', await page.getByRole('heading', { name: '系统管理员登录' }).isVisible())
  await page.getByText('可用', { exact: true }).waitFor({ timeout: 15000 })
  record('健康检查显示可用', true)

  await page.getByLabel('用户名', { exact: true }).fill(username)
  await page.getByLabel('密码', { exact: true }).fill(password)
  await page.getByRole('button', { name: '登录', exact: true }).click()

  let loginOutcome = null
  for (let attempt = 0; attempt < 120; attempt += 1) {
    const currentPath = new URL(page.url()).pathname
    if (currentPath !== '/login') {
      loginOutcome = 'navigated'
      break
    }
    const alert = page.locator('[role="status"]').first()
    if (await alert.isVisible().catch(() => false)) {
      const text = ((await alert.textContent()) ?? '').trim()
      if (text) throw new Error(`登录失败：${text}`)
    }
    await page.waitForTimeout(200)
  }
  if (!loginOutcome) throw new Error('登录请求超时，页面仍停留在登录页')

  let pathname = new URL(page.url()).pathname
  if (pathname === '/change-password') {
    record('强制修改密码生效', true)
    if (!newPassword) throw new Error('账号需要修改密码，但未提供 ADMIN_NEW_PASSWORD')
    await page.getByLabel('当前密码', { exact: true }).fill(password)
    await page.getByLabel('新密码', { exact: true }).fill(newPassword)
    await page.getByLabel('确认新密码', { exact: true }).fill(newPassword)
    await page.getByRole('button', { name: '保存新密码' }).click()
    await page.waitForURL((url) => new URL(url).pathname === '/', { timeout: 15000 })
    passwordChanged = true
    record('修改密码并进入总览', true)
  } else if (pathname === '/') {
    record('登录成功并进入总览', true)
  } else {
    const alertText = await page.locator('[role="status"]').first().textContent().catch(() => '')
    throw new Error(`登录后停在 ${pathname}：${alertText ?? ''}`)
  }

  const me = await page.evaluate(async () => {
    const response = await fetch('/api/v1/auth/me', { credentials: 'include' })
    return { status: response.status, body: await response.json() }
  })
  record(
    '会话恢复接口',
    me.status === 200 && me.body.username === username && me.body.must_change_password === false,
    `status=${me.status}, must_change_password=${me.body.must_change_password}`,
  )

  await page.getByRole('heading', { name: '总览' }).waitFor({ timeout: 15000 })
  await page.getByRole('link', { name: '管理教师账号' }).waitFor({ timeout: 15000 })
  const failureBanner = await page.getByText('部分数据加载失败').count()
  record('总览数据加载', failureBanner === 0, failureBanner ? '存在数据加载失败提示' : '')
  if (screenshotDir) await page.screenshot({ path: screenshot('overview.png'), fullPage: true })

  await page.getByRole('link', { name: '教师账号', exact: true }).click()
  await page.waitForURL('**/teachers')
  await page.getByRole('heading', { name: '教师账号' }).waitFor()
  await page.locator('table tbody tr', { hasText: username }).first().waitFor({ timeout: 15000 })
  await page.getByText('系统管理员', { exact: true }).first().waitFor()
  record('教师列表加载', true)
  if (screenshotDir) await page.screenshot({ path: screenshot('teachers.png'), fullPage: true })

  await page.getByRole('button', { name: '新建教师' }).click()
  const dialog = page.getByRole('dialog', { name: '新建教师' })
  await dialog.waitFor()
  const roleCheckboxes = dialog.getByRole('checkbox')
  record('新建教师对话框', (await roleCheckboxes.count()) === 4, `角色选项 ${await roleCheckboxes.count()}`)
  await roleCheckboxes.nth(2).check()
  await dialog.getByText('授权范围（至少选择一项）').waitFor()
  await dialog.getByText(/试点班级（班级 #\d+）/).waitFor()
  record('班主任范围可选班级', true)
  await dialog.getByRole('button', { name: '取消', exact: true }).click()

  await page.getByRole('link', { name: '班级', exact: true }).click()
  await page.waitForURL('**/classes')
  await page.getByRole('heading', { name: '班级', exact: true }).waitFor()
  await page.getByText('试点班级').first().waitFor({ timeout: 15000 })
  await page.getByText('正在加载班级…').waitFor({ state: 'hidden', timeout: 15000 })
  record('班级列表加载', true)

  await page.getByRole('button', { name: '新建班级' }).click()
  const classDialog = page.getByRole('dialog', { name: '新建班级' })
  await classDialog.waitFor()
  const schoolOptions = await classDialog.locator('select').nth(0).locator('option').count()
  const gradeOptions = await classDialog.locator('select').nth(1).locator('option').count()
  record('新建班级对话框', (await classDialog.locator('select').count()) === 3, `学校选项 ${schoolOptions}，年级选项 ${gradeOptions}`)
  await classDialog.getByRole('button', { name: '取消', exact: true }).click()

  await page.getByRole('link', { name: '设备', exact: true }).click()
  await page.waitForURL('**/devices')
  await page.getByRole('heading', { name: '教室设备' }).waitFor()
  await page.getByText('正在加载设备…').waitFor({ state: 'hidden', timeout: 15000 })
  record('设备页面加载', true)
  if (screenshotDir) await page.screenshot({ path: screenshot('devices.png'), fullPage: true })

  await page.getByRole('link', { name: '通知', exact: true }).click()
  await page.waitForURL('**/notifications')
  await page.getByRole('heading', { name: '通知', exact: true }).waitFor()
  await page.getByText('正在加载通知…').waitFor({ state: 'hidden', timeout: 15000 })
  record('通知页面加载', true)

  await page.getByRole('link', { name: '审计日志', exact: true }).click()
  await page.waitForURL('**/audit')
  await page.getByRole('heading', { name: '审计日志' }).waitFor()
  await page.getByText('auth.login').first().waitFor({ timeout: 15000 })
  record('审计日志加载', true)
  if (screenshotDir) await page.screenshot({ path: screenshot('audit.png'), fullPage: true })

  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(`${baseUrl}/`, { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: '总览' }).waitFor()
  const menuVisible = await page.getByRole('button', { name: '切换导航' }).isVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  record('移动端导航与布局', menuVisible && overflow <= 1, `overflow=${overflow}px`)
  if (screenshotDir) await page.screenshot({ path: screenshot('mobile-overview.png'), fullPage: true })

  await page.setViewportSize({ width: 1366, height: 900 })
  await page.goto(`${baseUrl}/`, { waitUntil: 'networkidle' })
  await page.getByRole('button', { name: '退出', exact: true }).click()
  await page.waitForURL('**/login')
  record('退出登录（CSRF 会话）', true)

  record('无前端脚本错误', consoleErrors.length === 0, consoleErrors.slice(0, 3).join(' | '))
} catch (error) {
  record('浏览器验收异常', false, error instanceof Error ? error.message : String(error))
  if (screenshotDir) await page.screenshot({ path: screenshot('failure.png'), fullPage: true }).catch(() => {})
  process.exitCode = 1
} finally {
  await browser.close()
  const summary = { baseUrl, passwordChanged, results, consoleErrors }
  if (summaryPath) {
    fs.mkdirSync(path.dirname(summaryPath), { recursive: true })
    fs.writeFileSync(summaryPath, JSON.stringify(summary, null, 2))
  }
  if (results.some((item) => !item.ok)) process.exitCode = 1
}
