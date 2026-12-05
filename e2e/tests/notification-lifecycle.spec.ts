import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const API = process.env.E2E_API_URL ?? 'http://127.0.0.1:8000'
const TEACHER_URL = process.env.E2E_TEACHER_URL ?? 'http://127.0.0.1:5174'
const CLASSROOM_URL = process.env.E2E_CLASSROOM_URL ?? 'http://127.0.0.1:5175'
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? 'AdminE2E!23'

interface ApiOptions {
  method?: string
  token?: string
  json?: unknown
  headers?: Record<string, string>
}

async function api<T>(
  request: APIRequestContext,
  pathname: string,
  options: ApiOptions = {},
): Promise<T> {
  const headers: Record<string, string> = { ...options.headers }
  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`
  }
  const response = await request.fetch(`${API}${pathname}`, {
    method: options.method ?? 'GET',
    headers,
    data: options.json,
  })
  const text = await response.text()
  if (!response.ok()) {
    throw new Error(`${options.method ?? 'GET'} ${pathname} -> ${response.status()} ${text}`)
  }
  return (text ? JSON.parse(text) : null) as T
}

function codeFromQr(payload: string): string {
  return new URL(payload).searchParams.get('code') ?? ''
}

function attachScreenshot(page: Page, name: string) {
  return page.screenshot().then((body) => test.info().attach(name, { body, contentType: 'image/png' }))
}

test('teacher publishes and classroom receives, acknowledges, grants access and re-binds', async ({
  request,
  browser,
  page: teacherPage,
}, testInfo) => {
  test.setTimeout(150_000)
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  const watchPage = (page: Page, label: string) => {
    page.on('console', (message) => {
      if (message.type() === 'error') {
        consoleErrors.push(`${label}: ${message.text()}`)
      }
    })
    page.on('pageerror', (error) => pageErrors.push(`${label}: ${String(error)}`))
  }
  watchPage(teacherPage, 'teacher')

  const title = `E2E 体检通知 ${Date.now()}`
  let adminToken = ''
  let teacherId = 0
  let deviceId = 0
  let notificationId = 0
  let credential!: {
    installationId: string
    enrollmentId: string
    enrollmentSecret: string
    classId: number
    devicePublicId: string
  }

  await test.step('准备班主任、教室设备和已发布通知', async () => {
    const adminLogin = await api<{ access_token: string }>(request, '/api/v1/auth/login', {
      method: 'POST',
      json: {
        username: 'admin',
        password: ADMIN_PASSWORD,
        client_type: 'desktop_teacher',
      },
    })
    adminToken = adminLogin.access_token
    const teacher = await api<{ id: number }>(request, '/api/v1/admin/users', {
      method: 'POST',
      token: adminToken,
      json: {
        username: 'e2e-lifecycle-teacher',
        display_name: 'E2E 生命周期教师',
        initial_password: 'TeacherInitE2E!',
        role_assignments: [
          {
            role_code: 'subject_teacher',
            scopes: [{ scope_type: 'class', class_id: 1 }],
          },
        ],
      },
    })
    teacherId = teacher.id

    const enrollment = await api<{
      enrollment_id: string
      enrollment_secret: string
      qr_payload: string
    }>(request, '/api/v1/device-enrollments', {
      method: 'POST',
      json: { installation_id: `e2e-${Date.now()}`, app_version: '0.1.0-e2e' },
    })
    const device = await api<{ id: number; public_id: string; class_id: number }>(
      request,
      `/api/v1/device-enrollments/${enrollment.enrollment_id}/bind`,
      {
        method: 'POST',
        token: adminToken,
        json: { pairing_code: codeFromQr(enrollment.qr_payload), class_id: 1 },
      },
    )
    deviceId = device.id
    credential = {
      installationId: `e2e-install-${Date.now()}`,
      enrollmentId: enrollment.enrollment_id,
      enrollmentSecret: enrollment.enrollment_secret,
      classId: 1,
      devicePublicId: device.public_id,
    }

    const created = await api<{ id: number; version: number }>(request, '/api/v1/notifications', {
      method: 'POST',
      token: adminToken,
      json: {
        class_id: 1,
        title,
        body: '请全体同学周五 14:00 到体育馆参加体检，携带体检表。',
        category: 'school',
        priority: 'important',
      },
    })
    notificationId = created.id
    await api(request, `/api/v1/notifications/${created.id}/publish`, {
      method: 'POST',
      token: adminToken,
      json: {},
    })
  })

  const classroomContext = await browser.newContext({
    viewport: { width: 1280, height: 800 },
  })
  const classroomPage = await classroomContext.newPage()
  watchPage(classroomPage, 'classroom')
  await classroomContext.addInitScript((value) => {
    localStorage.setItem('class-notice:device-credential', JSON.stringify(value))
  }, credential)

  await test.step('教室端接收并上报送达/展示', async () => {
    await classroomPage.goto(CLASSROOM_URL, { waitUntil: 'networkidle' })
    await expect(classroomPage.locator('.notice-title')).toContainText(title, {
      timeout: 20_000,
    })
    await classroomPage.waitForTimeout(1500)
  })

  await test.step('教师端登录、强制改密并查看服务端状态', async () => {
    await teacherPage.goto(TEACHER_URL, { waitUntil: 'networkidle' })
    await teacherPage.locator('.auth-form input[type="text"]').fill('e2e-lifecycle-teacher')
    await teacherPage.locator('.auth-form input[type="password"]').fill('TeacherInitE2E!')
    await teacherPage.getByRole('button', { name: '登录', exact: true }).click()
    await teacherPage.waitForSelector('.auth-form input[autocomplete="new-password"]')
    const passwordInputs = teacherPage.locator('.auth-form input[type="password"]')
    await passwordInputs.nth(0).fill('TeacherInitE2E!')
    await passwordInputs.nth(1).fill('TeacherChosenE2E!')
    await passwordInputs.nth(2).fill('TeacherChosenE2E!')
    await teacherPage.getByRole('button', { name: '保存并进入工作区' }).click()
    await teacherPage.waitForSelector('.app-shell')
    await teacherPage.locator('.notice-card', { hasText: title }).click()
    await expect(teacherPage.locator('.status-version')).toContainText('1 次')
    await expect(teacherPage.locator('.status-version')).toContainText('展示')
  })

  await test.step('教师确认、转告并刷新时间线', async () => {
    await teacherPage.getByRole('button', { name: '确认通知' }).click()
    await expect(teacherPage.locator('.status-timeline')).toContainText('教师首次确认', {
      timeout: 20_000,
    })
    await teacherPage.waitForTimeout(1200)
    await teacherPage.getByRole('button', { name: '转告', exact: true }).click()
    await teacherPage.locator('.inline-confirm input[type="text"]').fill('已转告年级组')
    await teacherPage.getByRole('button', { name: '确认转告' }).click({ force: true })
    await expect(teacherPage.locator('.status-timeline')).toContainText('教师转告', {
      timeout: 20_000,
    })
    await attachScreenshot(teacherPage, 'teacher-status-after')
  })

  await test.step('教室端断网继续展示缓存并在恢复后联网', async () => {
    await classroomPage.route('**/api/v1/**', (route) => route.abort())
    await classroomPage.reload({ waitUntil: 'domcontentloaded' })
    await expect(classroomPage.locator('.notice-title')).toContainText(title, {
      timeout: 20_000,
    })
    await expect(classroomPage.locator('.offline-banner')).toBeVisible()
    await attachScreenshot(classroomPage, 'classroom-offline-cache')

    const status = await api<{
      versions: Array<{ delivered_count: number; displayed_count: number }>
    }>(request, `/api/v1/notifications/${notificationId}/status`, {
      token: adminToken,
    })
    expect(status.versions[0].delivered_count).toBe(1)
    expect(status.versions[0].displayed_count).toBe(1)

    await classroomPage.unroute('**/api/v1/**')
    await classroomPage.reload({ waitUntil: 'networkidle' })
    await expect(classroomPage.locator('.status-pill', { hasText: '网络在线' })).toBeVisible({
      timeout: 20_000,
    })
  })

  await test.step('教室端生成授权码，教师扫码授权', async () => {
    const grantResponsePromise = classroomPage.waitForResponse(
      (response) =>
        response.url().includes('/api/v1/device/teacher-grant-codes') &&
        response.request().method() === 'POST',
    )
    await classroomPage.getByRole('button', { name: '教师授权' }).click()
    const grantResponse = await grantResponsePromise
    const grantCode = (await grantResponse.json()) as { qr_payload: string }
    await expect(classroomPage.locator('.grant-dialog .qr-frame img')).toBeVisible()
    await attachScreenshot(classroomPage, 'classroom-teacher-grant')

    await teacherPage.getByRole('button', { name: '教师授权' }).click()
    await teacherPage.locator('.device-grant-dialog textarea').fill(grantCode.qr_payload)
    await teacherPage.getByRole('button', { name: '确认授权' }).click()
    await expect(teacherPage.locator('body')).toContainText('已获得班级 #1 的设备授权', {
      timeout: 20_000,
    })
  })

  await test.step('教师端应用并保存本机模板', async () => {
    await teacherPage.getByRole('button', { name: '新建通知' }).first().click()
    await teacherPage.waitForSelector('.editor-panel')
    await teacherPage.locator('.template-row select').selectOption({ label: '作业提醒' })
    await expect(teacherPage.getByLabel('标题')).toHaveValue('作业提醒')
    await teacherPage.getByRole('button', { name: '保存当前内容为模板' }).click()
    await teacherPage.locator('.template-save input').fill('E2E 自定义模板')
    await teacherPage.locator('.template-save button.primary-button').click({ force: true })
    await expect(teacherPage.locator('.template-chip')).toContainText('E2E 自定义模板')
    await attachScreenshot(teacherPage, 'teacher-templates')
    await teacherPage.locator('.editor-actions').getByRole('button', { name: '取消' }).click()
    await teacherPage.waitForSelector('.editor-panel', { state: 'detached' })
  })

  await classroomContext.close()

  await test.step('设备撤销后班主任重新绑定新设备', async () => {
    await api(request, `/api/v1/devices/${deviceId}/revoke`, {
      method: 'POST',
      token: adminToken,
      json: {},
    })
    await api(request, '/api/v1/admin/classes/1', {
      method: 'PATCH',
      token: adminToken,
      json: { homeroom_teacher_id: teacherId },
    })
    const enrollment = await api<{ qr_payload: string }>(request, '/api/v1/device-enrollments', {
      method: 'POST',
      json: { installation_id: `e2e-rebind-${Date.now()}`, app_version: '0.1.0-e2e' },
    })
    await teacherPage.getByRole('button', { name: '绑定设备' }).click()
    await teacherPage.locator('.device-grant-dialog textarea').fill(enrollment.qr_payload)
    await teacherPage.getByRole('button', { name: '确认绑定' }).click()
    await expect(teacherPage.locator('body')).toContainText('设备已绑定到班级 #1', {
      timeout: 20_000,
    })
    await attachScreenshot(teacherPage, 'teacher-bind-device')
  })

  const unexpectedConsoleErrors = consoleErrors.filter(
    (message) => !message.includes('net::ERR_FAILED'),
  )
  expect(pageErrors, pageErrors.join('\n')).toEqual([])
  expect(unexpectedConsoleErrors, unexpectedConsoleErrors.join('\n')).toEqual([])
  await testInfo.attach('summary.json', {
    body: JSON.stringify({ title, deviceId, teacherId, consoleErrors }, null, 2),
    contentType: 'application/json',
  })
})
