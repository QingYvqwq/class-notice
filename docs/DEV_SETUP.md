# 本地开发环境

本文件说明当前仓库如何启动、迁移和测试。服务端、管理 WebUI、Windows 教师端/教室端和 Android 教师端均已接入真实 API；页面不模拟登录成功、通知列表或设备状态。

## 1. 前置条件

- Python 3.12 或更高版本。本仓库当前使用 Python 3.14 验证。
- Node.js 20 或更高版本；当前使用 Node 24。
- MySQL 8（开发和生产数据库）。
- WebView2 Runtime（Windows 10/11 通常已安装）。
- 编译 Tauri 桌面端还需要：
  - Rust 稳定工具链（rustup）
  - Visual Studio Build Tools，包含 MSVC 和 Windows SDK
  - Tauri 2 CLI 已作为各桌面端 devDependency

当前开发机情况：WebView2、Rust stable、MSVC Build Tools 2022 和 Windows SDK 已安装；教室端和教师端 Tauri 壳均已通过 `tauri build --no-bundle` 编译，并可启动主窗口。

## 2. 服务端

```powershell
cd server
py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock
.venv\Scripts\python.exe -m pip install -e . --no-deps
Copy-Item ..\.env.example .env
# 编辑 .env，填入本地 MySQL 连接
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

健康检查：

- `GET http://127.0.0.1:8000/health/live`
- `GET http://127.0.0.1:8000/health/ready`

依赖变更后更新锁文件：

```powershell
.venv\Scripts\python.exe -m pip freeze --exclude-editable > requirements.lock
```

### 认证接口

已实现：

- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `GET /api/v1/auth/sessions`
- `DELETE /api/v1/auth/sessions/{id}`
- `PATCH /api/v1/auth/password`
- 管理员账号 API：`/api/v1/admin/users` 及角色、密码重置、撤销会话接口

WebUI 使用 HttpOnly + Secure Cookie（生产环境 Secure）和 CSRF Cookie；桌面端使用 Bearer Session Token。WebUI 系统管理员会话 TTL 仍为 PENDING（P03），未配置 `WEB_ADMIN_SESSION_TTL_MINUTES` 时系统管理员 WebUI 登录会返回 503，这是有意的安全保护。当前本地测试可在 `server/.env` 中临时设置：

```text
WEB_ADMIN_SESSION_TTL_MINUTES=60
```

该值只是本地测试占位，不是最终产品决定。

Cookie 会话的变更请求需要把 `cn_csrf` Cookie 的值放入 `X-CSRF-Token` 请求头；Bearer 会话不需要。

### 班级与设备基础

已实现：

- `GET /api/v1/classes`、`GET /api/v1/classes/{id}`：按有效范围过滤班级。
- `PATCH /api/v1/admin/classes/{id}`：系统管理员分配/更换当前班主任。
- `POST /api/v1/device-enrollments`：未绑定设备创建一次性配对会话。
- `GET /api/v1/device-enrollments/{id}`：设备用 `X-Enrollment-Secret` 查询配对状态。
- `POST /api/v1/device-enrollments/{id}/bind`：当前班主任首次绑定。
- `GET /api/v1/devices`、`GET /api/v1/devices/{id}`：按班级范围查看设备。
- `POST /api/v1/devices/{id}/revoke`、`POST /api/v1/devices/{id}/re-pair`：系统管理员撤销/重新配对。
- `POST /api/v1/device/heartbeat`：设备使用 Bearer 凭证上报心跳。
- `POST /api/v1/device/teacher-grant-codes`：已绑定设备生成任课教师扫码授权码。
- `POST /api/v1/device-enrollments/{id}/grant-teacher`：任课教师扫码获得本班查看/确认/转告权限。
- `POST /api/v1/devices/{id}/teacher-grants/{teacher_user_id}/revoke`：系统管理员或当前班主任撤销教师设备授权。

配对码具体 TTL 仍为 PENDING（P02）。未配置 `PAIRING_CODE_TTL_SECONDS` 时 enrollment 返回 503；本地测试可在 `server/.env` 临时设置：

```text
PAIRING_CODE_TTL_SECONDS=600
```

设备的 enrollment secret 在绑定时作为设备 Bearer 凭证使用；服务端只保存其摘要，不保存明文。教师授权持续到管理员撤权或账号停用，不设自动到期。

### 增量同步、WebSocket 与审计

已实现：

- `GET /api/v1/sync/active`、`GET /api/v1/sync/history`：设备获取所属班级有效/历史通知。
- `GET /api/v1/sync/changes?since_cursor=`：按服务端单调变更游标补偿。
- `POST /api/v1/sync/ack`：设备确认已应用游标。
- `GET /api/v1/sync/state`：班级游标、服务端时间和在线状态。
- `POST /api/v1/auth/ws-ticket`、`POST /api/v1/device/ws-ticket`：一次性 WS 票据。
- `WS /ws/v1`：首条消息 `auth`，成功后接收事件；当前为单进程连接注册表。
- 通知发布/修改/撤销、设备送达/展示、确认和转告会写入同步变更并广播。
- `GET /api/v1/admin/audit-logs`：系统管理员查询审计日志。

非测试环境会启动进程内后台调度：周期检查定时发布和设备离线；也可手动运行 `python -m app.cli.publish_due`。WebSocket 断线补偿仍以 HTTP 同步为准。

### 图片附件

已实现：

- `POST /api/v1/attachments`（multipart）：最多 9 张/通知，单文件 ≤50 MB，总量 ≤100 MB。
- 服务端读取实际内容，校验 PNG/JPEG/WebP 签名和基本尺寸，不信任扩展名或客户端 MIME。
- 随机存储文件名，附件目录与代码目录分离；数据库只保存元数据和存储标识。
- `GET /api/v1/attachments/{id}`：元数据。
- `GET /api/v1/attachments/{id}/content`：授权下载。
- 附件关联通知版本；只能向当前版本上传；同步通知响应包含当前版本附件元数据，设备可通过 `/api/v1/device/attachments/{id}/content` 下载。
- 已发布通知的附件随历史保留。

图片格式白名单仍为 PENDING（Q06），当前默认 JPEG/PNG/WebP 仅为实现默认，不是最终产品决定。当前校验是签名/尺寸级校验，完整解码和恶意图片扫描仍需在格式策略确认后加强。

本地默认存储目录为 `server/var/attachments`，生产必须配置到代码目录之外。

### 通知事件

已实现：

- `POST /api/v1/notifications/{id}/events`：设备用 Bearer 凭证上报 delivered/displayed。
- `POST /api/v1/notifications/{id}/acknowledge`：教师确认；服务端按通知版本只记录首次确认者。
- `POST /api/v1/notifications/{id}/forward`：只有该版本首次确认者可以转告。
- 写事件接口必须提供 `Idempotency-Key` 请求头；重复键返回原结果或冲突。
- 修改通知后旧版本确认记录保留；新版本可以被重新首次确认。

### 通知核心

已实现：

- `GET /api/v1/notifications`、`GET /api/v1/notifications/{id}`
- `POST /api/v1/notifications` 创建草稿
- `PATCH /api/v1/notifications/{id}` 修改并递增版本
- `POST /api/v1/notifications/{id}/publish`
- `POST /api/v1/notifications/{id}/revoke`
- `GET /api/v1/notifications/{id}/history`

默认有效期：普通 24 小时、重要 72 小时、紧急 7 天。自定义有效期需要配置 `MAX_NOTIFICATION_VALIDITY_HOURS`，本地测试可设置：

```text
MAX_NOTIFICATION_VALIDITY_HOURS=168
```

该值只是测试占位，最终最大期限仍为 PENDING（P01）。未来时间的 `publish_at` 会保存在 `scheduled_for`，当前需要由定时发布服务/任务把到期通知切换为 published；本阶段提供了 `publish_due_notifications()` 服务函数和本地 CLI；自动调度将在同步/后台任务阶段接入。可手动执行：

```powershell
cd server
.venv\Scripts\python.exe -m app.cli.publish_due
```

### 首次管理员初始化

必须在服务器本机执行，不提供公网初始化接口。交互式输入密码，不写入日志：

```powershell
cd server
.venv\Scripts\python.exe -m app.cli.bootstrap_admin
```

非交互本地测试可使用环境变量，但不要把真实密码写入仓库或 shell 历史：

```powershell
$env:BOOTSTRAP_ADMIN_PASSWORD = "仅本地测试密码"
.venv\Scripts\python.exe -m app.cli.bootstrap_admin --username admin
Remove-Item Env:\BOOTSTRAP_ADMIN_PASSWORD
```

初始化完成后会创建系统管理员、基础角色、试点学校/年级/班级、审计记录和 `bootstrap_completed` 标记；重复执行会被拒绝。

### 测试

```powershell
cd server
.venv\Scripts\python.exe -m pytest
```

测试使用 SQLite 临时数据库，不读取生产 MySQL。生产数据库迁移仍按 MySQL 目标维护。

### PENDING 参数

`server/app/core/config.py` 为以下参数保留了可选配置项，未配置时为 `None`：

- `WEB_ADMIN_SESSION_TTL_MINUTES`
- `WEB_ADMIN_IDLE_TIMEOUT_MINUTES`
- `WINDOWS_SESSION_TTL_MINUTES`
- `DEVICE_CREDENTIAL_TTL_MINUTES`
- `PAIRING_CODE_TTL_SECONDS`
- `MAX_NOTIFICATION_VALIDITY_HOURS`

这些参数未确认前不得写死。心跳 20 秒、离线 60 秒、丢失 3 次已确认，可直接使用。

## 3. 管理 WebUI

```powershell
cd admin-web
npm install
npm run dev
```

默认开发地址：`http://127.0.0.1:5173`。Vite 代理把 `/health` 和 `/api` 转发到 `http://127.0.0.1:8000`。

构建检查：

```powershell
npm run build
```

管理端已接入真实登录、教师账号、班级（可新建）、班主任、设备、通知和审计页面；所有写操作需系统管理员权限并通过服务端 CSRF 校验。

## 4. 教师端与教室端

### 教室端（阶段 3）

教室端 Web 部分已接入真实设备配对、通知同步、WebSocket、心跳、附件和本地缓存。

```powershell
cd classroom-desktop
npm install
Copy-Item .env.example .env
npm run dev
```

默认开发地址：`http://127.0.0.1:5175`。当前 `.env.example` 与生产构建默认指向试点 IP：
`https://113.207.105.205:51443`；本地联调时可在 `.env` 覆盖为
`VITE_API_BASE_URL=http://127.0.0.1:8000` 或模拟器宿主地址。未绑定设备时，
配对页提供折叠的“服务器设置”，可测试连接、保存或恢复打包默认值；更改服务器
会清空旧配对会话和本地缓存。

服务端 `CORS_ORIGINS` 必须包含开发地址和 Tauri WebView origin。试点服务器当前为：

```text
CORS_ORIGINS=https://113.207.105.205:51443,http://tauri.localhost,https://tauri.localhost,tauri://localhost
```

本地开发可追加 `http://127.0.0.1:5175,http://localhost:5175`。若桌面端切换到其他
服务端地址，该服务端也必须允许对应的 Tauri origin；Android 原生请求不受浏览器
CORS 限制。

启动后：

1. 点击“生成配对二维码”。
2. 当前班主任通过教师端扫描二维码，并调用 `POST /api/v1/device-enrollments/{id}/bind` 完成绑定。
3. 教室端轮询到 `bound` 后使用 enrollment secret 作为设备 Bearer 凭证，开始心跳、WebSocket 和 HTTP 同步。
4. 通知到达后自动展示；重要通知有本地合成提示音；紧急通知持续到教师确认或撤销。
5. 图片在当前版本附件全部接收后自动打开应用内查看器，支持上一张/下一张、方向键和 Esc；多条通知同时触发图片时的排队策略仍为 PENDING（P07）。

本地缓存与凭证：

- Tauri 运行时尝试使用 `tauri-plugin-sql` 的 SQLite 缓存，并通过 Rust `keyring` 写入 Windows 凭据管理器。
- 浏览器开发模式使用 IndexedDB 缓存和 `localStorage` 凭证，界面会明确标注“开发模式，非生产安全存储”。不能把浏览器回退当作生产安全方案。
- 缓存只保存本班通知、历史、同步游标和已上报事件幂等键；同步失败时保留现有缓存。

检查：

```powershell
npm run typecheck
npm test
npm run build
```

测试覆盖通知有效期/主展示区排序、时间解析、重连退避和缓存损坏恢复；WebSocket、离线缓存、实时推送、确认结束展示、设备撤权与重新配对已使用真实服务端和 Edge 无头浏览器做过联调验证。

### 教师端（阶段 4）

```powershell
cd teacher-desktop
npm install
Copy-Item .env.example .env
npm run dev
```

默认开发地址：`http://127.0.0.1:5174`。`.env.example` 当前指向试点 IP；
本地联调时在 `.env` 覆盖 `VITE_API_BASE_URL=http://127.0.0.1:8000`。登录页提供
折叠的“服务器设置”，可测试连接、保存或恢复打包默认值，修改后立即使用新地址登录。

服务端 `CORS_ORIGINS` 必须同时包含开发地址和 Tauri WebView origin
（`http://tauri.localhost`、`https://tauri.localhost`、`tauri://localhost`），
否则桌面端登录和连接测试会被浏览器 CORS 拦截。

已实现：

- 登录、首次登录强制改密、会话恢复、注销。
- Tauri 使用 Windows 凭据管理器保存桌面会话；浏览器开发模式回退 `localStorage` 并在界面标注非生产。
- 多会话查看与撤销、账号内修改密码。
- 按权限范围读取班级与通知列表，按状态/优先级筛选。
- 新建草稿、修改（版本递增）、立即发布、定时发布、撤销、版本历史。
- 图片上传（客户端预检 9 张/50 MB/100 MB，服务端最终校验）与应用内查看器。
- 通知确认、首次确认者转告、按班级范围的 WebSocket 实时刷新。
- `GET /api/v1/notifications/{id}/status` 状态面板：按通知版本展示送达/展示次数、首次确认者、转告记录和时间线，应用重启后仍可读取。
- 首次绑定教室设备：扫描/粘贴 `class-notice://enroll?...`，选择班级并调用 bind；仅当前班主任可成功。
- 任课教师设备授权：教师端可用摄像头或粘贴 `class-notice://teacher-grant?...`；教室端在“教师授权”对话框生成一次性二维码。
- 系统预置通知模板，以及保存在本机的教师自定义模板（可删除）；自定义模板暂不跨设备同步。
- Tauri 托盘（显示主窗口/退出）和 Windows 系统通知；关闭窗口默认隐藏到托盘，重要通知事件在窗口未聚焦时推送。
- 加载、空、错误、无班级范围、会话失效状态。

检查：

```powershell
npm run typecheck
npm test
npm run build
```

测试覆盖时间解析、权限判断、附件预检、排序、重连退避、设备链接解析和模板校验。登录、强制改密、通知生命周期、状态面板、确认/转告、模板、教室端授权码、教师扫码授权和首次设备绑定已使用真实服务端与 Edge 无头浏览器联调。

当前限制：

- 摄像头扫描依赖 Windows 摄像头权限；自动化环境无摄像头，当前验证了粘贴授权流程和二维码解析，摄像头实机路径仍需在目标设备上手工确认。
- 自定义模板保存在本机 WebView 存储，不跨设备同步；若需要服务端同步，必须先补充契约和 API。
- 系统通知是否显示取决于 Windows 通知权限；托盘隐藏/退出需在编译后的 Tauri 窗口手工验收。
- 自定义有效期最大期限仍为 PENDING（P01），界面不提供自定义有效期。

### Tauri 桌面壳

```powershell
npm run tauri dev
npm run tauri build
```

当前环境已安装 WebView2、Rust stable、MSVC Build Tools 2022 和 Windows SDK。可用以下命令复查：

```powershell
npm run tauri -- info
```

`bundle.active=true`、目标为 NSIS，安装包输出在
`src-tauri/target/release/bundle/nsis/`。教师端与教室端均已生成安装包；教师端和
教室端已用编译后的 WebView2 应用通过公网 IP 完成验证：教师端真实登录、读取班级、
WebSocket 显示“实时已连接”，教室端成功生成配对二维码。Windows 凭据管理器写入、
摄像头扫码和系统通知仍需在目标机器手工确认。

### 试点客户端地址与证书

- 教师端 / 教室端：默认 `https://113.207.105.205:51443`；生产构建不依赖 `.env` 覆盖。
- 服务端使用自签名 IP 证书（SHA-256 SPKI `NRRle4CfQ07aVkiulEaStn5X0Xn6tf0W+zl3N6jUhOM=`），
  桌面端通过 WebView2 的 `--ignore-certificate-errors-spki-list` 只在应用内固定该公钥，
  不修改 Windows 受信任根证书；安装包同时包含
  `certs/class-notice-ip.pem`，供运维查看或手工信任。
- Android 教师端：release 默认同一 IP；证书放在
  `app/src/main/res/raw/class_notice_ip.pem`，通过 `network_security_config.xml`
  仅对该 IP 生效，release 禁止明文流量。debug 变体允许明文以便本地模拟器联调。
- admin-web 是浏览器页面，无法自动把证书加入浏览器信任；访问时仍需处理自签名证书警告。
- 桌面端跨域依赖服务端 `CORS_ORIGINS` 包含 `http://tauri.localhost`、
  `https://tauri.localhost` 和 `tauri://localhost`。
- 更换服务器 IP 或重新签发证书时，必须同步更新两个桌面端的
  `additionalBrowserArgs` SPKI、Android 的 `class_notice_ip.pem`、
  `network_security_config.xml` 中的域名以及客户端默认地址；否则客户端会拒绝连接。

## 5. MySQL 与备份

本地 MySQL 8.4 LTS 可用压缩包运行，不需要管理员安装：

```powershell
# 解压 mysql-8.4.x-winx64.zip 后初始化并启动（示例端口 3307）
mysql-8.4.x-winx64\bin\mysqld.exe --initialize-insecure --basedir=... --datadir=...
mysql-8.4.x-winx64\bin\mysqld.exe --basedir=... --datadir=... --port=3307 --bind-address=127.0.0.1 --mysqlx=0 --console
```

```sql
CREATE DATABASE class_notice_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'app_user'@'127.0.0.1' IDENTIFIED BY '请替换为本地密码';
GRANT ALL PRIVILEGES ON class_notice_test.* TO 'app_user'@'127.0.0.1';
FLUSH PRIVILEGES;
```

迁移和服务端测试：

```powershell
cd server
$env:DATABASE_URL = "mysql+pymysql://app_user:密码@127.0.0.1:3307/class_notice_test"
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m alembic downgrade base   # 回滚演练
.venv\Scripts\python.exe -m alembic upgrade head

# 同一套 pytest 在 MySQL 上运行（仅允许测试库）
$env:CLASS_NOTICE_TEST_MYSQL_URL = $env:DATABASE_URL
.venv\Scripts\python.exe -m pytest -q
```

备份与恢复（数据库和附件一起打包，清单含 SHA-256；脚本不会输出密码）：

```powershell
cd server
$env:DATABASE_URL = "mysql+pymysql://app_user:密码@127.0.0.1:3307/class_notice_test"
$env:MYSQLDUMP_BIN = "C:\path\to\mysqldump.exe"   # 生产环境在 PATH 时可省略
.venv\Scripts\python.exe -m app.cli.backup --output var/backups

# 恢复到显式指定、已存在的空库；--yes 表示明确确认恢复
$env:MYSQL_BIN = "C:\path\to\mysql.exe"
.venv\Scripts\python.exe -m app.cli.restore `
  --backup var\backups\class-notice-YYYYMMDD-HHMMSS `
  --target-database-url "mysql+pymysql://app_user:密码@127.0.0.1:3307/class_notice_restore" `
  --attachments-dir var\restored-attachments --force --yes
```

SQLite 开发库同样支持备份/恢复，目标路径必须显式给出。备份保留周期、异地目标和加密仍为 PENDING（Q08），生产备份不能只放在同一块磁盘。

本地密码不要提交到 Git。生产环境数据库不得直接暴露公网。

## 5.1 端到端测试

```powershell
cd e2e
npm install
npm test
```

测试运行器会初始化临时 SQLite 数据库、构建并启动教师端/教室端预览和真实 API，然后使用系统 Edge 执行 Playwright 测试。默认占用 8000/5174/5175 端口；运行产物写入 `e2e/.runtime`、`test-results`，不提交 Git。未安装 Edge 时需改用 Playwright Chromium。

## 5.2 Android 教师端

```powershell
cd android-teacher
# JDK 17；Android SDK Platform 36 + Build-Tools 36
$env:ANDROID_HOME = "C:\path\to\android-sdk"
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:testDebugUnitTest
```

- 打包默认 API：`https://113.207.105.205:51443`（debug/release 相同）；自签名证书固定在 `res/raw/class_notice_ip.pem`，仅对该 IP 生效。
- 覆盖：`-PclassNoticeApiBaseUrl=http://<host>:8000`。
- 登录页提供折叠的“服务器设置”，可测试连接、保存或恢复打包默认值；地址保存在普通 SharedPreferences（不是密钥），修改后会清除本地旧会话。
- Debug 允许明文 HTTP；release 不允许。生产必须 HTTPS/WSS。
- 会话 token 使用 Android Keystore AES-GCM 加密存储；不使用普通 SharedPreferences 明文。
- APK：`android-teacher/app/build/outputs/apk/debug/app-debug.apk`。

Android 教师端已实现登录、强制改密、会话恢复、注销、角色/范围读取、班级展示、教室在线状态、班主任扫码/粘贴配对内容绑定教室设备，以及通知创建和立即发布。确认/转告、附件、教师设备授权和 WebSocket 实时同步仍待后续阶段。

设备验证限制：当前开发机 Android SDK/AVD 已安装，但固件虚拟化未启用（`Virtualization Enabled In Firmware: No`），模拟器无法启动；也没有连接真实 Android 设备。因此 APK 编译、JVM 单元测试和真实 API 集成测试已完成，但 UI、摄像头扫码和通知发送闭环尚未在设备/模拟器上验收。启用 VT-x/AMD-V 或连接设备后按 `android-teacher/README.md` 的手工清单验证。

## 6. 当前阶段边界

- 阶段 2 服务端已实现认证、班级、设备绑定、通知生命周期、版本、确认/转告、附件、同步、WebSocket 和审计。
- 阶段 3 教室端 Web 部分已实现真实配对、凭证、缓存、同步、实时事件、心跳、送达/展示上报和图片查看器；Tauri 壳已编译。
- 阶段 4 教师端已实现登录、强制改密、会话、通知生命周期、附件、确认/转告、状态读取、首次设备绑定、教师设备授权、模板、托盘和 Windows 系统通知。
- 阶段 5 已完成 SQLite/MySQL 全量测试（各 38 passed）、MySQL 迁移 up/down/up、数据库+附件备份恢复演练和可重复 Playwright 主链路测试；详见 `docs/development/PHASE5_TEST_REPORT.md`。
- 管理 WebUI 已实现登录、教师、班级（含新建）、设备、通知和审计管理；系统管理员 WebUI 会话 TTL（P03）仍是试点临时值。
- Android 教师端已实现登录/安全会话、教室在线状态、扫码绑定教室设备和通知发送；通知详情/附件/确认转告和实时同步尚未接入，设备 UI 验收受固件虚拟化限制。
- 通知状态读取接口 `GET /api/v1/notifications/{id}/status` 已加入契约并通过测试；契约版本更新为 0.4.0-phase4。
- 摄像头扫码、Windows 系统通知、真实教室硬件/校园网络和 HTTPS/WSS 生产部署仍需目标环境验收；浏览器开发模式不能代表生产安全存储。
- 运行时 WebSocket 依赖 `websockets`，已加入 `server/pyproject.toml` 和 `requirements.lock`。
- PENDING 参数通过配置或明确未实现返回，不写死：P01 最大有效期、P02 二维码 TTL、P03 WebUI TTL、P04 CSRF/Origin 最终策略、P05 Windows token 轮换、P06 管理员登录策略、P07 多通知图片排队、Q03 紧急提示音、Q06 图片格式等。
