# Android 教师端

Kotlin + Jetpack Compose 的教师移动客户端。复用现有 FastAPI 服务端、账号体系、角色/范围、通知和事件契约，不另建业务后端。

## 当前阶段

**Android 阶段 1：登录与安全会话**

已实现：

- 用户名/密码登录（`client_type=desktop_teacher`，Bearer 不透明会话）。
- 首次登录强制修改临时密码。
- 启动时使用 Android Keystore 中加密保存的 token 恢复会话，并调用 `/api/v1/auth/me` 校验。
- 读取服务端返回的角色、范围和 `/api/v1/classes` 班级列表。
- 主动注销；服务端撤销会话或停用账号后，下一次请求返回 401，客户端清除本地凭证。
- 加载、登录失败、网络失败、会话恢复失败、无角色/无班级等状态。
- 深色/浅色主题、软键盘适配、真实服务端数据。

尚未实现（后续阶段）：

- 通知列表/详情/筛选/分页。
- 通知创建、图片上传、发布、修改、撤销。
- 确认、转告、版本历史和服务端状态时间线。
- 二维码扫描、设备首次绑定、教师授权。
- WebSocket 前台实时同步、应用内提醒。
- 系统通知/后台推送（未接入第三方推送服务；需要单独方案和确认）。

## 技术栈

- Kotlin 2.2.21，JDK 17
- Android Gradle Plugin 8.13.2，Gradle 8.13
- Jetpack Compose（Compose BOM 2025.12.01），Material 3
- AndroidX Activity/Lifecycle、Kotlin Coroutines/StateFlow
- Retrofit 2.11 + OkHttp 4.12 + kotlinx.serialization
- Android Keystore AES-GCM（会话 token）

未引入 Room；阶段 1 没有离线缓存需求。没有引入任何第三方推送 SDK。

## 工程结构

```text
app/src/main/java/com/classnotice/teacher/
├── data/
│   ├── local/        KeystoreTokenStore（Android Keystore 加密）
│   ├── network/      Retrofit API、DTO、错误映射、TokenHolder
│   └── repository/   SessionRepository（登录/恢复/注销/权限会话）
├── domain/model/     教师、角色、范围、班级
├── ui/
│   ├── auth/         登录、强制改密、AuthViewModel
│   ├── home/         账号与范围首页
│   ├── theme/        Compose 主题
│   ├── SessionScreens.kt
│   └── TeacherApp.kt
├── AppContainer.kt
├── ClassNoticeApplication.kt
└── MainActivity.kt
```

关键业务逻辑位于 Repository/ViewModel，不写在 Compose 页面中；服务端是会话和权限的最终权威。

## 构建

前置条件：

- JDK 17。
- Android SDK Platform 36、Build-Tools 36。
- 可用 Android 设备或已启用硬件虚拟化的模拟器。
- 网络可访问 Google Maven、Maven Central 和 Gradle 分发包。

```bash
cd android-teacher
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest
```

Windows：

```powershell
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:testDebugUnitTest
```

APK 输出：

```text
app/build/outputs/apk/debug/app-debug.apk
app/build/outputs/apk/release/app-release-unsigned.apk
```

### Release 签名

release 构建默认不签名。试点使用仓库外的长期 keystore 手工签名，禁止把
keystore 或密码提交到仓库；后续版本必须继续使用同一密钥，否则无法覆盖安装。

```bash
apksigner sign \
  --ks <keystore.jks> --ks-key-alias class-notice \
  --ks-pass file:<password-file> \
  --out app/build/outputs/apk/release/app-release-signed.apk \
  app/build/outputs/apk/release/app-release-unsigned.apk

apksigner verify --print-certs app/build/outputs/apk/release/app-release-signed.apk
```

### 服务器地址

Debug 与 release 默认使用试点 IP：

```text
https://113.207.105.205:51443
```

本地开发或测试环境可以覆盖打包默认值：

```bash
./gradlew :app:assembleDebug -PclassNoticeApiBaseUrl=http://10.0.2.2:8000
./gradlew :app:assembleRelease -PclassNoticeApiBaseUrl=https://<正式域名>
```

登录页提供折叠的“服务器设置”：

- 默认收起，只显示“服务器设置”；
- 展开后可填写服务器根地址、测试 `/health/ready`、保存或恢复打包默认值；
- 地址保存在普通 SharedPreferences（不是密钥），修改后会清除本地旧会话并回到登录状态；
- 切换打包的试点 IP 可以正常测试；其他自签名服务端会被 Android 证书校验拒绝，生产应使用受信任证书。

试点 IP 使用自签名证书，证书公钥固定在
`app/src/main/res/raw/class_notice_ip.pem`，并通过
`app/src/main/res/xml/network_security_config.xml` 只对该 IP 生效；
不会关闭 Android 的全局证书校验。

Debug 变体允许明文 HTTP 以便本地联调；release 变体禁止明文流量，只信任
系统根证书和上述试点 IP 证书。

## 本地联调

服务端需要监听可被模拟器访问的地址（模拟器访问宿主机用 `10.0.2.2`）：

```bash
cd server
.venv/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

首次登录账号由管理员创建，`must_change_password=true`；APP 会要求设置新密码。

Android 网络/会话层可选集成测试（不启动模拟器，直接使用真实服务端）：

```bash
CLASS_NOTICE_ANDROID_TEST_API_URL=http://127.0.0.1:8000 \
CLASS_NOTICE_ANDROID_TEST_USERNAME=<test-user> \
CLASS_NOTICE_ANDROID_TEST_PASSWORD=<test-password> \
./gradlew :app:testDebugUnitTest
```

也可以通过 Gradle 属性传入，避免把密码写入 shell 环境：

```bash
./gradlew :app:testDebugUnitTest \
  -PandroidTestApiUrl=http://127.0.0.1:8000 \
  -PandroidTestUsername=<test-user> \
  -PandroidTestPassword=<test-password>
```

未提供这些变量时，集成测试会跳过；普通单元测试仍会执行。

## 安全说明

- 会话 token 只用 Android Keystore AES-GCM 加密后保存；不写入普通 SharedPreferences 明文。
- 不使用 `Log` 输出 token、密码或完整请求体；OkHttp 日志仅 BASIC 并脱敏 Authorization。
- `allowBackup=false`，避免自动备份复制会话数据。
- 服务端仍负责会话、角色、范围、账号停用和撤权校验；客户端只做展示和状态清理。
- 生产必须使用 HTTPS/WSS；debug 明文仅用于本地联调。
- 未接入后台推送；App 进程停止后不会收到实时事件，不得声称已实现后台通知。

## 当前环境限制

阶段 1 开发机已安装 JDK 17、Android SDK 36、Build-Tools 36 和 AVD，但固件虚拟化（VT-x/AMD-V）未启用，Android 模拟器无法启动；没有连接真实 Android 设备。因此本轮完成了 APK 编译、单元测试和真实 API 的会话层集成测试，但**未完成设备/模拟器上的 UI 登录闭环验证**。启用固件虚拟化或连接设备后，应安装 `app-debug.apk` 并手工验证：

1. 登录 → 强制改密 → 首页显示真实班级/角色。
2. 杀掉并重开 APP，恢复会话。
3. 主动注销。
4. 管理员撤销会话/停用账号后，APP 下一次操作回到登录页。

## API 契约差异与遗留

- 通知列表/详情响应只有 `created_by` 用户 ID，没有发布者显示名；阶段 2 需要决定是否扩展契约或仅显示 ID。
- 通知列表未包含 `class_name`；客户端可用 `/api/v1/classes` 映射。
- 服务端没有移动端后台推送基础设施；只支持前端 WebSocket ticket + HTTP 同步。未经确认不接入第三方推送。
- 二维码 TTL、最大有效期、密码强度等 PENDING 参数不写死。
