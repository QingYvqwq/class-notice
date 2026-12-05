import { spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import net from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const E2E_ROOT = path.dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = path.dirname(E2E_ROOT)
const SERVER_ROOT = path.join(REPO_ROOT, 'server')
const TEACHER_ROOT = path.join(REPO_ROOT, 'teacher-desktop')
const CLASSROOM_ROOT = path.join(REPO_ROOT, 'classroom-desktop')
const RUNTIME = path.join(E2E_ROOT, '.runtime')
const IS_WINDOWS = process.platform === 'win32'
const NPM = IS_WINDOWS ? 'npm.cmd' : 'npm'
const PYTHON = IS_WINDOWS
  ? path.join(SERVER_ROOT, '.venv', 'Scripts', 'python.exe')
  : path.join(SERVER_ROOT, '.venv', 'bin', 'python')

const API_PORT = 8000
const TEACHER_PORT = 5174
const CLASSROOM_PORT = 5175
const ADMIN_PASSWORD = 'AdminE2E!23'

const children = []
let stopping = false

function log(message) {
  console.log(`[e2e] ${message}`)
}

function ensureExists(target, description) {
  if (!fs.existsSync(target)) {
    throw new Error(`${description}不存在：${target}`)
  }
}

function sqliteUrl(file) {
  return `sqlite:///${file.replace(/\\/g, '/')}`
}

function portFree(port) {
  return new Promise((resolve) => {
    const server = net.createServer()
    server.once('error', () => resolve(false))
    server.once('listening', () => server.close(() => resolve(true)))
    server.listen(port, '127.0.0.1')
  })
}

async function waitForUrl(url, timeoutMs = 90_000) {
  const deadline = Date.now() + timeoutMs
  let lastError = null
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url)
      if (response.ok) {
        return
      }
      lastError = new Error(`HTTP ${response.status}`)
    } catch (error) {
      lastError = error
    }
    await new Promise((resolve) => setTimeout(resolve, 500))
  }
  throw new Error(`等待 ${url} 超时：${lastError?.message ?? 'unknown'}`)
}

function startProcess(name, command, args, options = {}) {
  const logFile = path.join(RUNTIME, `${name}.log`)
  const stream = fs.createWriteStream(logFile, { flags: 'a' })
  const child = spawn(command, args, {
    cwd: options.cwd ?? REPO_ROOT,
    env: options.env ?? process.env,
    stdio: ['ignore', 'pipe', 'pipe'],
    shell: options.shell ?? false,
  })
  child.stdout.pipe(stream)
  child.stderr.pipe(stream)
  child.on('exit', (code) => {
    if (!stopping && code !== 0 && code !== null) {
      log(`${name} 退出，code=${code}，日志：${logFile}`)
    }
  })
  children.push(child)
  return child
}

function runSync(name, command, args, options = {}) {
  log(name)
  const result = spawnSync(command, args, {
    cwd: options.cwd ?? REPO_ROOT,
    env: options.env ?? process.env,
    stdio: 'inherit',
    shell: options.shell ?? false,
  })
  if (result.status !== 0) {
    throw new Error(`${name} 失败，exit=${result.status}`)
  }
}

function stopChildren() {
  stopping = true
  for (const child of children.reverse()) {
    if (child.exitCode !== null) {
      continue
    }
    if (IS_WINDOWS) {
      spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
    } else {
      child.kill('SIGTERM')
    }
  }
}

async function main() {
  ensureExists(PYTHON, '服务端虚拟环境 Python')
  fs.rmSync(RUNTIME, { recursive: true, force: true })
  fs.mkdirSync(RUNTIME, { recursive: true })

  for (const port of [API_PORT, TEACHER_PORT, CLASSROOM_PORT]) {
    if (!(await portFree(port))) {
      throw new Error(`端口 ${port} 已被占用，请先停止相关开发服务器`)
    }
  }

  const dbPath = path.join(RUNTIME, 'e2e.db')
  const attachmentsDir = path.join(RUNTIME, 'attachments')
  fs.mkdirSync(attachmentsDir, { recursive: true })
  const runtimeEnv = {
    ...process.env,
    E2E_DB_PATH: dbPath,
    E2E_ATTACHMENTS_DIR: attachmentsDir,
    E2E_ADMIN_PASSWORD: ADMIN_PASSWORD,
  }

  runSync('初始化 E2E 数据库', PYTHON, [path.join(E2E_ROOT, 'seed.py')], {
    env: runtimeEnv,
    cwd: REPO_ROOT,
  })

  if (!process.argv.includes('--skip-build')) {
    const buildEnv = {
      ...runtimeEnv,
      VITE_API_BASE_URL: `http://127.0.0.1:${API_PORT}`,
    }
    runSync('构建教师端', NPM, ['run', 'build'], {
      cwd: TEACHER_ROOT,
      env: buildEnv,
      shell: IS_WINDOWS,
    })
    runSync('构建教室端', NPM, ['run', 'build'], {
      cwd: CLASSROOM_ROOT,
      env: buildEnv,
      shell: IS_WINDOWS,
    })
  }

  const apiEnv = {
    ...runtimeEnv,
    DATABASE_URL: sqliteUrl(dbPath),
    APP_ENV: 'development',
    LOG_LEVEL: 'WARNING',
    PAIRING_CODE_TTL_SECONDS: '600',
    WEB_ADMIN_SESSION_TTL_MINUTES: '60',
    MAX_NOTIFICATION_VALIDITY_HOURS: '168',
    ATTACHMENT_STORAGE_DIR: attachmentsDir,
    CORS_ORIGINS: [
      `http://127.0.0.1:${TEACHER_PORT}`,
      `http://localhost:${TEACHER_PORT}`,
      `http://127.0.0.1:${CLASSROOM_PORT}`,
      `http://localhost:${CLASSROOM_PORT}`,
      'http://tauri.localhost',
      'tauri://localhost',
    ].join(','),
    WS_PUBLIC_URL: `ws://127.0.0.1:${API_PORT}/ws/v1`,
  }

  startProcess(
    'api',
    PYTHON,
    ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(API_PORT)],
    { cwd: SERVER_ROOT, env: apiEnv },
  )
  await waitForUrl(`http://127.0.0.1:${API_PORT}/health/ready`)

  startProcess(
    'teacher',
    NPM,
    ['run', 'preview', '--', '--port', String(TEACHER_PORT), '--host', '127.0.0.1', '--strictPort'],
    { cwd: TEACHER_ROOT, env: runtimeEnv, shell: IS_WINDOWS },
  )
  await waitForUrl(`http://127.0.0.1:${TEACHER_PORT}/`)

  startProcess(
    'classroom',
    NPM,
    [
      'run',
      'preview',
      '--',
      '--port',
      String(CLASSROOM_PORT),
      '--host',
      '127.0.0.1',
      '--strictPort',
    ],
    { cwd: CLASSROOM_ROOT, env: runtimeEnv, shell: IS_WINDOWS },
  )
  await waitForUrl(`http://127.0.0.1:${CLASSROOM_PORT}/`)

  const playwrightBin = path.join(
    E2E_ROOT,
    'node_modules',
    '.bin',
    IS_WINDOWS ? 'playwright.cmd' : 'playwright',
  )
  ensureExists(playwrightBin, 'Playwright 可执行文件（请先在 e2e 目录执行 npm install）')

  log('启动 Playwright，使用系统 Edge')
  const testResult = spawnSync(playwrightBin, ['test'], {
    cwd: E2E_ROOT,
    env: {
      ...runtimeEnv,
      E2E_API_URL: `http://127.0.0.1:${API_PORT}`,
      E2E_TEACHER_URL: `http://127.0.0.1:${TEACHER_PORT}`,
      E2E_CLASSROOM_URL: `http://127.0.0.1:${CLASSROOM_PORT}`,
      E2E_ADMIN_PASSWORD: ADMIN_PASSWORD,
    },
    stdio: 'inherit',
    shell: IS_WINDOWS,
  })
  if (testResult.status !== 0) {
    throw new Error(`Playwright 测试失败，exit=${testResult.status}`)
  }
}

process.on('SIGINT', () => {
  stopChildren()
  process.exit(130)
})

try {
  await main()
  log('全部 E2E 测试通过')
} catch (error) {
  console.error(`[e2e] ${error instanceof Error ? error.message : String(error)}`)
  process.exitCode = 1
} finally {
  stopChildren()
}
