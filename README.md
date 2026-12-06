# 班级信息传递平台（Class Notice）

V1 单班级试点项目。当前包含 Python/FastAPI 服务端、Windows 教师端与教室端、管理 WebUI，以及完成阶段 1（登录与安全会话）的 Android 教师端。试点服务端已部署在 `https://113.207.105.205:51443`（自签名 IP 证书）。

## 开始前
1. 阅读 `docs/PRD.md`。
2. 阅读 `docs/OPEN_QUESTIONS.md`，不要让 Agent 自行猜测未决业务规则。
3. 阅读 `AGENTS.md`。所有 Claude Code 窗口都必须遵守。
4. 先完成架构设计和接口契约，再并行开发。
5. 生产服务器暂时不要作为开发环境。

## 目录
- `server/`：后端（由开发阶段创建）
- `teacher-desktop/`：Windows 教师端
- `classroom-desktop/`：Windows 教室端
- `android-teacher/`：Android 教师端（Kotlin + Jetpack Compose，阶段 1）
- `admin-web/`：管理 WebUI（教师、班级、设备、通知、审计）
- `deploy/`：Docker、TLS、OpenResty、备份与试点部署脚本
- `release/`：试点安装包与 APK（含 SHA-256 校验值）
- `docs/`：需求、架构、权限、测试、部署规范
- `contracts/`：API、事件、数据契约
- `prompts/`：分阶段 Claude Code 提示词
- `scripts/`：工程辅助脚本

## 架构与契约

- `docs/ARCHITECTURE.md`：模块边界、进程结构、数据流与部署约束
- `docs/ERD.md`：数据模型、ER 图、约束与索引
- `docs/DECISIONS.md`：架构决策记录（ADR）
- `docs/IMPLEMENTATION_PLAN.md`：分阶段实施计划
- `contracts/openapi.yaml`：OpenAPI 3.1 REST 契约（含 A/B/C 分类）
- `contracts/websocket-events.md`：WebSocket 事件契约（含通知版本、心跳与 PENDING 参数边界）

当前架构与契约已完成阶段 0 审计：A/CONFIRMED 基础可冻结，B/PROPOSED 和 PENDING 参数仍需确认；开发 Agent 不得自行写死 PENDING 参数。

## 本地开发

环境准备、服务端启动、迁移、管理员初始化、前端构建和 Tauri 前置条件见 `docs/DEV_SETUP.md`。

## 试点发布

- 服务端：`https://113.207.105.205:51443`，WebSocket：`wss://113.207.105.205:51443/ws/v1`
- 管理 WebUI：`https://113.207.105.205:51443/`
- 安装包目录：`release/2026-12-06/`（Windows NSIS 安装包、Android APK、公共证书、`SHA256SUMS.txt`）
- Windows 与 Android 客户端已内置并固定试点自签名证书；admin-web 使用浏览器访问，仍会提示证书警告，需要手工信任 `release/2026-12-06/class-notice-ip.pem`。
- 部署状态与限制：`docs/deployment/PILOT_DEPLOYMENT_STATUS.md`

## 重要约定
- 不允许把密钥、`.env`、证书私钥、生产数据库备份提交到 Git。试点公共证书 `class-notice-ip.pem` 和发布安装包除外。
- 不允许直接在生产服务器上开发。
- 每个阶段完成后必须测试、提交 Git、推送远程仓库。
- 没有通过验收的阶段，不得标记完成。
- 不允许 Agent 擅自修改已冻结的接口和业务规则。
