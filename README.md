# Class Notice

班级信息传递平台：教师发布通知，教室端可靠展示，服务端负责权限、版本、确认/转告、设备状态与审计。仓库包含完整的服务端、管理 WebUI、Windows 教师端、Windows 教室端和 Android 教师端。

> 当前为单班级试点版本。Windows 安装包与 Android APK 见 [GitHub Releases](https://github.com/QingYvqwq/class-notice/releases)。试点服务器使用自签名 IP 证书，Windows/Android 客户端已内置信任；管理 WebUI 由浏览器访问，需要手动信任证书。

## 功能

- 通知草稿、修改、立即/定时发布、撤销和版本历史。
- 教室设备一次性配对、撤销与重新配对；当前班主任才能完成首次绑定。
- WebSocket 实时推送 + HTTP 增量同步；断网后使用本地缓存恢复。
- 通知送达/展示事件、首次确认者、转告记录和按版本的状态时间线。
- 教师账号、角色范围、班级班主任、设备、通知和审计日志管理。
- Windows/Android 教师端显示教室设备在线状态，Android 支持扫码绑定和发送通知。
- 附件上传与图片查看，服务端校验类型、大小和实际内容。

## 架构

```text
Admin WebUI ─┐
Teacher (Win) ─┼── HTTPS / WSS ── FastAPI ── MySQL 8
Teacher (Android) ─┤
Classroom (Win) ───┘
```

- 服务端：Python 3.12+、FastAPI、SQLAlchemy 2、Alembic、Pydantic、MySQL 8。
- 桌面端：Tauri 2 + Vue 3 + TypeScript。
- Android：Kotlin + Jetpack Compose。
- 管理 WebUI：Vue 3 + Vite + Pinia + Tailwind CSS。
- 模块化单体，不依赖 Redis/Celery/Kubernetes。

## 仓库结构

```text
server/             FastAPI 服务端、迁移、CLI 与测试
contracts/          OpenAPI 与 WebSocket 事件契约
admin-web/          管理 WebUI
teacher-desktop/    Windows 教师端（Tauri）
classroom-desktop/  Windows 教室端（Tauri）
android-teacher/    Android 教师端（Gradle）
e2e/                Playwright 端到端测试
deploy/             Docker、TLS、OpenResty、备份与安装脚本
docs/               产品、架构、API、测试与部署文档
docs/development/   分阶段开发记录、检查表与 Agent 提示词
```

## 快速开始

### 1. 服务端

要求：Python 3.12+、MySQL 8。

```powershell
cd server
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock
.venv\Scripts\python.exe -m pip install -e . --no-deps
Copy-Item ..\.env.example .env
# 编辑 .env，填入 MySQL 连接与本地开发参数
.venv\Scripts\alembic.exe upgrade head
```

初始化管理员（密码只在首次创建时使用）：

```powershell
$env:BOOTSTRAP_ADMIN_PASSWORD = "请设置临时密码"
.venv\Scripts\python.exe -m app.cli.bootstrap_admin --username admin
```

启动 API：

```powershell
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

健康检查：`GET http://127.0.0.1:8000/health/ready`。

### 2. 管理 WebUI

```powershell
cd admin-web
npm install
npm run dev
```

开发服务器默认把 `/api` 和 `/health` 代理到 `http://127.0.0.1:8000`；生产构建输出 `admin-web/dist`，由反向代理同源提供。

### 3. Windows 教师端 / 教室端

要求：WebView2、Rust stable、MSVC Build Tools 与 Windows SDK。

```powershell
cd teacher-desktop   # 或 classroom-desktop
npm install
Copy-Item .env.example .env
npm run tauri dev
npm run tauri build  # 生成 NSIS 安装包
```

`.env.example` 是打包默认服务器地址；也可以在客户端登录页/配对页的“服务器设置”中修改。自签名证书的信任范围与更换证书步骤见 `docs/DEV_SETUP.md`。

### 4. Android 教师端

要求：JDK 17、Android SDK Platform 36、Build-Tools 36。

```bash
cd android-teacher
./gradlew :app:assembleDebug
```

Release 构建默认使用同一服务器地址，需要外部长期 keystore 签名：

```bash
./gradlew :app:assembleRelease -PclassNoticeApiBaseUrl=https://<server>:<port>
apksigner sign --ks <keystore> --ks-pass file:<password-file> \
  --out app/build/outputs/apk/release/app-release-signed.apk \
  app/build/outputs/apk/release/app-release-unsigned.apk
```

### 5. 测试

```powershell
# 服务端
cd server
.venv\Scripts\python.exe -m pytest -q

# 桌面端
cd teacher-desktop
npm test
npm run build
# classroom-desktop 同理

# Android
cd android-teacher
./gradlew :app:testDebugUnitTest

# 端到端（需要 Edge；会启动临时服务端和客户端）
cd e2e
npm install
npm test
```

## 配置与安全

- 不提交 `.env`、数据库密码、管理员密码、Token、私钥或生产备份；仓库只包含示例值。
- 管理员 WebUI 使用 HttpOnly Cookie + CSRF；桌面/Android 使用 Bearer 会话。
- 服务端是权限与状态的唯一权威，客户端只做展示和交互。
- 生产部署必须使用受信任的 TLS 证书。当前试点 IP 证书为自签名；客户端通过证书固定信任，管理 WebUI 需要手动安装证书。
- 修改服务器 IP、域名或证书后，必须同步更新客户端默认地址、证书固定值和 Android network security config。
- Windows 安装包当前未做 Authenticode 签名；Android release 使用独立 keystore，更新必须使用同一密钥。

## 文档

- [产品需求](docs/PRD.md)
- [架构](docs/ARCHITECTURE.md)
- [数据模型](docs/ERD.md)
- [接口契约](contracts/openapi.yaml) / [WebSocket 事件](contracts/websocket-events.md)
- [开发环境与构建](docs/DEV_SETUP.md)
- [部署](docs/DEPLOYMENT.md) / [Docker 资产](deploy/README.md)
- [测试计划](docs/TEST_PLAN.md)

## 发布

- 安装包与 APK：[GitHub Releases](https://github.com/QingYvqwq/class-notice/releases)
- 发布产物带 `SHA256SUMS.txt`，下载后请校验。

## 已知限制

- 域名备案、受信任证书与正式生产部署尚未完成。
- Android 尚未在真机完成摄像头扫码、通知和 UI 闭环验收。
- 教室端运行时仍可能回退到 IndexedDB 缓存，需排查 `tauri-plugin-sql` 加载问题。
- `PAIRING_CODE_TTL_SECONDS`、`WEB_ADMIN_SESSION_TTL_MINUTES`、`MAX_NOTIFICATION_VALIDITY_HOURS` 等参数仍为试点值，最终策略见 `docs/OPEN_QUESTIONS.md`。
- 真实异地/加密备份、保留周期和监控告警尚未实现。
