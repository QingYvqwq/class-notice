# 实施计划（V1）

> 状态：架构阶段计划，尚未开始业务代码实现。任务拆分以可独立验收的小阶段为单位；每个阶段通过测试后单独 commit 并 push，不得积攒到最后一次性提交。

## 0. 计划原则

- 先冻结 A 类/CONFIRMED 契约，再开发依赖这些契约的模块。
- B 类/PROPOSED 可先做接口骨架和 Mock，但不得把候选语义当作最终行为交付。
- PENDING 参数通过配置项或明确未实现返回，不得写死；Q16/Q17 业务规则已确认。
- 服务端是业务权限和状态的唯一权威；客户端不重复实现核心权限规则。
- 每个阶段有明确输入、输出、验收标准、测试命令和 Git 提交要求。
- V1 不引入 Redis、Celery、Kafka 或微服务；如确实需要，必须单独提出理由和资源影响。

## 1. 契约冻结门禁

| 类别 | 内容 | 开发前状态 |
|---|---|---|
| A / CONFIRMED | 组织基础、账号基础、角色关系、通知基本字段、通知版本、修改历史、事件关联版本、按版本首次确认、审计追加、设备与班级一对一、教师设备授权能力、心跳参数、本地附件、认证方向 | 可冻结基础契约 |
| B / PROPOSED | 最大有效期、二维码 TTL、WebUI 会话参数、图片格式、图片排队、管理员剩余权限、备份参数、API 错误实现细节 | 可做骨架，不得冻结对外语义 |
| PENDING | Q01 最大有效期、Q06 图片格式、Q07 排队、Q08 备份、Q09 剩余权限、Q13 会话参数、Q14 告警、Q15 时段 | 必须等待开发者确认 |

**架构冻结前必须完成：**

1. 审阅 `docs/ERD.md`、`docs/DECISIONS.md`、`contracts/openapi.yaml`、`contracts/websocket-events.md`。
2. 确认 A 类契约没有引用未决业务规则。
3. 确认 B/PENDING 标注清晰，客户端不会误按最终契约实现。
4. OpenAPI 3.1 通过语法/结构校验。
5. 管理员初始化与建号路径已确认。
6. 认证/会话方向已确认；仅 PENDING 参数需要在对应模块实现前确认。

---

## 2. 阶段 0：架构设计与契约审查

### 目标

完成可审查的架构、数据模型、REST/WS 契约、决策记录和实施计划，明确待决策边界。

### 输入

- `PRD.md`、`OPEN_QUESTIONS.md`、`PERMISSIONS.md`、`ARCHITECTURE.md`、`DATABASE.md`、`API_SPEC.md`、`TEST_PLAN.md`、`DEPLOYMENT.md`。
- 本阶段用户输入的技术栈和业务规则。

### 前置依赖

- 产品决策同步分支已提交；Q05、Q12 等已确认决策可引用；未决项标记为 PENDING。

### 输出

- `docs/ERD.md`。
- `docs/DECISIONS.md`。
- `docs/IMPLEMENTATION_PLAN.md`。
- `contracts/openapi.yaml`。
- `contracts/websocket-events.md`。
- 对 `docs/ARCHITECTURE.md`、`docs/DATABASE.md`、`docs/API_SPEC.md` 的入口更新。

### 验收标准

- ERD 覆盖组织、账号、角色、授权范围、设备、通知、事件、确认、转告、修改历史、审计、会话。
- OpenAPI 3.1 可解析；错误结构、分页、认证、权限错误、文件上传、通知、教师、设备、管理、健康检查均有定义。
- WebSocket 事件包含发送方、接收方、触发条件、结构、鉴权、幂等、补发、持久化属性。
- Q01/Q07/Q09 等 PENDING 参数、Q11/Q16/Q17 已确认规则均有明确标注，不把待决策写成已决定。
- 管理员初始化和建号路径可执行、可审计、无公网无保护入口。

### 测试/检查

- YAML 解析。
- OpenAPI 3.1 结构校验（使用可用校验器，或在报告中说明未安装校验器及替代检查）。
- `git diff --check`。
- 跨文档检索：旧规则、Q 编号、权限矩阵、心跳/版本表述一致。

### Git

- 分支：`feature/architecture-contracts`。
- 提交：`docs: add architecture and API contracts`。
- 推送功能分支；不直接推 `main`。如无法创建 PR，提供 PR 所需信息。

### 并行

本阶段不并行开发业务代码。

---

## 3. 阶段 1：工程基础

### 目标

建立可运行、可测试、可迁移的服务端、管理 WebUI、教师端和教室端工程骨架，并提供管理员初始化能力；不实现业务功能。

### 输入

- 已审查的 A 类契约和 `docs/DECISIONS.md` 中已确认的技术栈。
- MySQL 开发库和测试库配置说明（不提交真实密码）。

### 输出

建议目录（可在实现时微调，但模块边界保持）：

```text
server/
  pyproject.toml
  alembic.ini
  app/
    main.py
    core/            # 配置、日志、错误、安全基础
    db/              # engine、session、base
    modules/         # 空模块骨架，不实现业务
    cli/             # bootstrap-admin 等本地命令
  migrations/
    versions/
  tests/
    unit/
    integration/
    fixtures/
admin-web/           # Vue 3 + TypeScript + Vite + Router + Pinia + Tailwind + shadcn-vue 骨架
teacher-desktop/     # Tauri 2 + Vue 3 + TypeScript 骨架
classroom-desktop/   # Tauri 2 + Vue 3 + TypeScript + SQLite 骨架
docs/DEV_SETUP.md    # 本地开发/环境变量/运行说明
```

具体工作：

1. Python 项目与依赖锁定；Python 版本、FastAPI、SQLAlchemy 2、Alembic、Pydantic、Uvicorn、MySQL 驱动。
2. Pydantic Settings 配置；`.env` 不入库；提供 `.env.example` 占位；禁止默认生产密码；为最大有效期、二维码 TTL、WebUI 会话参数、图片排队等 PENDING 参数提供配置占位，不得写死。
3. SQLAlchemy 2 异步/同步驱动选型（在实现中统一，不在本计划中强制）；数据库连接池和超时。
4. Alembic 初始化；空库升级到基线；迁移链可重复部署。
5. 结构化日志、request_id、异常处理器、统一错误信封。
6. 健康检查 `/health/live`、`/health/ready`。
7. 管理员初始化 CLI：
   - `bootstrap-admin` 仅本地执行。
   - 交互式读取或从安全环境变量读取初始密码；不得输出密码到日志。
   - 创建首个系统管理员和基础角色/权限/试点学校/年级/班级。
   - 写入审计；设置初始化标记；重复执行被拒绝。
   - 不提供公网无保护初始化端点。
8. 管理 WebUI 工程骨架：路由、Pinia、Tailwind/shadcn-vue、API 客户端占位、登录页壳（不接真实业务）。
9. 教师端 Tauri 工程骨架：窗口、托盘、API 客户端占位、登录页壳。
10. 教室端 Tauri 工程骨架：窗口、托盘、SQLite 连接占位、设备 enrollment 页面壳。
11. 环境变量模板、Git 忽略规则检查、开发文档；WebView2 Runtime 安装说明。
12. 部署基础：systemd/Nginx 配置模板或脚本位置；如不引入 Docker，需在开发文档中说明。
13. 测试数据库与 pytest 基础设施；前端 typecheck/build；lint/format/type 检查（工具在实现时选定并锁定）。
14. CI 可后续加入；至少本地可重复执行测试。

### 验收标准

- 空库迁移成功；重复部署不产生破坏性变更。
- 服务启动，健康检查通过。
- `bootstrap-admin` 只在空库/未初始化时成功；重复执行安全失败；日志不含密码。
- 统一错误响应可被测试断言。
- 管理 WebUI、教师端、教室端骨架可安装依赖、typecheck/build；不包含真实业务功能。
- 教师端/教室端骨架可启动；教室端 SQLite 连接占位可运行；WebView2 说明完整。
- 开发文档写明本地启动、环境变量、迁移、测试和部署基础。
- 基础测试通过。

### 测试要求

- 配置加载/缺失配置失败。
- 迁移从空库执行。
- 健康检查。
- bootstrap 幂等/拒绝重复初始化。
- 日志敏感信息检查。
- 三个前端骨架的 typecheck/build；Tauri 骨架可启动。
- 空状态/加载/错误壳的真实反馈（不得只交静态页）。

### 依赖

- 阶段 0 的 A 类契约和管理员初始化方案确认。

### 并行

- 服务端骨架、管理 WebUI 骨架、教师端骨架、教室端骨架可按独立 worktree 并行准备，但不得共享工作目录。
- 单主 Agent 负责契约和集成；可最多派生一个后端专项和一个客户端专项 Agent。

### Git

建议提交：

- `feat(server): add application skeleton and configuration`
- `feat(server): add database foundation and migrations`
- `feat(server): add health checks and error handling`
- `feat(server): add bootstrap admin CLI`
- `feat(admin-web): add Vue application skeleton`
- `feat(teacher): add Tauri application skeleton`
- `feat(classroom): add Tauri application skeleton`

每个提交通过测试后 push。

---

## 4. 阶段 2：核心业务服务端

按小阶段拆分，禁止把全部模块一次提交。

### 2.1 身份、认证与会话

- 目标：教师登录/登出、当前用户、会话列表/撤销、密码修改、管理员密码重置；登录限速；会话安全。
- 输出：sessions 表、认证中间件、Cookie/Bearer 支持、CSRF 适用性、审计。
- 依赖：阶段 1；ADR-008 方向已确认，TTL/CSRF 参数 PENDING。
- 验收：多设备登录、注销后 token 失效、停用账号会话失效、密码重置强制修改、登录限速、日志无敏感信息；WebUI 系统管理员有期限，其他账号/设备不自动到期但可撤销。
- 测试：正确/错误密码、锁定/限速、会话过期/撤销、多设备、CSRF、账号停用、权限调整后失效。
- 并行：与 2.2 基础组织结构可部分并行，但账号模型需先定。

### 2.2 组织结构、教师账号、角色与权限

- 目标：学校/年级/班级基础数据；管理员创建/查询/修改/停用教师账号；角色分配；授权范围调整；审计。
- 输出：组织表、users/roles/permissions/user_roles/permission_scopes、管理员 API、审计。
- 依赖：2.1；Q09 对管理权限仍有待定部分。
- 验收：管理员建号、停用、角色/范围调整；多角色有效权限；服务端拒绝越权；审计记录。
- 测试：各角色组合、范围边界、账号停用、角色调整、审计。
- 并行：可与 2.3 设备基础并行，但设备授权依赖 2.2 的角色。

### 2.3 设备配对、绑定、凭证和状态

- 目标：设备 enrollment、班主任首次绑定、设备 token、查询状态、注销、重新配对、任课教师授权；二维码 TTL 配置化。
- 输出：classroom_devices、device_credentials、device_binding_events、device_teacher_grants、device_pairing_codes、设备 API、审计。
- 依赖：2.2；Q11 授权规则已确认，二维码 TTL PENDING（P02）。
- 验收：一班一设备唯一约束并发安全；旧凭证撤销；二维码短时一次性；设备不能访问其他班级；任课教师获得查看/确认/转告且不含设备管理；撤权/账号停用立即失效；绑定事件审计。
- 测试：并发绑定、重复配对码、过期码、设备 token 轮换/撤销、教师授权撤销、越权设备。
- 并行：首次绑定和教师授权可做；TTL 配置化。

### 2.4 通知创建、发布、修改、撤销和附件

- 目标：草稿、发布、定时发布、版本历史、撤销、分类/优先级、展示时长、默认业务有效期、最大有效期配置；附件上传。
- 输出：notifications、notification_revisions、notification_attachments、通知 API、附件 API、审计。
- 依赖：2.2；默认有效期已确认，最大有效期 PENDING（P01）；版本模型已确认；图片格式 PENDING（Q06）。
- 验收：有发布权限教师可直接发布普通/重要/紧急通知；无待审核；修改递增版本并保留前后内容；撤销权限范围正确；附件 9/50MB/100MB 限制；文件实际内容验证。
- 测试：发布/修改/撤销、版本递增、权限、并发、附件边界、无审核入口、默认有效期。

### 2.5 首次确认、转告和事件

- 目标：送达/展示/撤销/修改/无法送达事件、按版本首次确认唯一、只有该版本首次确认者可转告、事件幂等、审计。
- 输出：notification_events、notification_acknowledgements、notification_forwards、事件 API、审计。
- 依赖：2.4；版本和事件关联已确认。
- 验收：并发确认每个版本只有一个成功；旧版本确认保留且不自动成为新版本确认；非该版本首次确认者不能转告；重复事件不重复写入；离线伪造请求被服务端拒绝。
- 测试：并发确认、跨版本确认、转告权限、幂等、事件顺序。

### 2.6 实时推送、同步和离线补偿

- 目标：WebSocket 连接、鉴权票据、事件推送、心跳、增量同步、游标、全量修复、版本补偿。
- 输出：WS 端点、sync_changes、sync API、客户端同步协议、断线补偿。
- 依赖：2.4/2.5；心跳参数和版本同步规则已确认。
- 验收：WS 断开后 HTTP 同步补齐；重复/乱序安全；同步失败不破坏服务端；设备只收到本班数据；心跳 20/60/3 和退避 2/4/8/16/30 按配置实现。
- 测试：断线、重连、丢消息、乱序、重复、游标过期、越权订阅、版本补偿。

### 2.7 审计、管理 API 与运维接口

- 目标：审计查询、系统状态、备份状态占位、管理员建号/停用/重置密码 API、操作二次确认。
- 输出：audit API、admin API、operations 健康/状态。
- 依赖：2.1/2.2；Q09 管理权限待定。
- 验收：关键操作可审计；管理员 API 受权限保护；日志脱敏；备份状态只读展示，不伪造。
- 测试：权限、审计、敏感信息、异常路径。

### 阶段 2 Git

每个子阶段独立提交，例如：

- `feat(server): implement authentication and sessions`
- `feat(server): add teacher accounts roles and scopes`
- `feat(server): add device pairing and credentials`
- `feat(notification): implement lifecycle and revisions`
- `feat(acknowledgement): enforce first confirmer`
- `feat(sync): add incremental sync and websocket recovery`
- `feat(server): add audit and admin operations`

---

## 5. 阶段 3：教室端（Windows）

### 目标

实现设备独立认证、首次配对、通知同步、SQLite 缓存、离线展示、自动重连和图片查看器边界。

### 输入

- 阶段 2 的 A 类 API/WS 契约；B/PENDING 参数标记。
- 教室端技术栈 Tauri 2 + Vue 3 + TypeScript + SQLite。

### 输出

1. Tauri 工程骨架、托盘、开机自启动、安全存储。
2. 未绑定二维码/enrollment 流程。
3. 设备凭证安全保存、轮换/注销处理。
4. SQLite schema：本班通知、历史、状态、同步游标；迁移与损坏恢复。
5. HTTP 同步 + WebSocket 实时接收 + 心跳 20 秒/离线 60 秒/丢失 3 次/退避 2/4/8/16/30 秒。
6. 主通知区/次要列表、优先级排序、展示时长、紧急通知确认/撤销后结束、版本刷新。
7. 离线状态栏；继续展示缓存；不逐条提示过期；不伪造事件；恢复后按版本同步。
8. 图片查看器：接收校验后自动打开、前后切换、方向键、Esc/关闭、不轮播、不锁定；多通知排队 PENDING（P07）。
9. 错误、加载、空、离线状态；不抢焦点、不全屏锁定。

### 验收标准

- 设备首次配对和重新配对可用；旧凭证失效。
- 断网继续展示缓存，状态栏离线；恢复后同步一致。
- 同步失败不破坏缓存。
- 不显示审核入口；不产生待审核。
- 图片限制和查看器已确认行为实现；多通知排队 PENDING。
- 教室端不直接连接 MySQL。

### 测试

- SQLite 迁移/损坏恢复。
- 断网、重连、重复事件、同步失败。
- 设备绑定/注销/更换、旧凭证失效。
- 多分辨率/窗口尺寸、托盘、开机自启动。
- 图片查看器前后切换/方向键/Esc/关闭/不轮播；多通知排队待 PENDING。

### 依赖与并行

- 依赖阶段 2.3/2.4/2.5/2.6。
- 可在契约 A 类稳定后先做骨架和 Mock；PENDING 参数不得写死。

### Git

按子阶段提交，例如：

- `feat(classroom): add tauri shell and device enrollment`
- `feat(classroom): add sqlite cache and sync`
- `feat(classroom): add notification display and offline state`
- `feat(classroom): add image viewer boundary`

---

## 6. 阶段 4：Windows 教师端

### 目标

实现教师登录、通知发布/管理、修改/撤销、状态查看、附件上传和重要事件推送。

### 输入

- 阶段 2 API/WS 契约；阶段 1 bootstrap CLI 和阶段 2 管理 API 用于账号准备。

### 输出

1. Tauri 工程、登录、会话安全存储、多设备会话。
2. 通知列表、筛选、详情、创建/编辑/发布、定时发布。
3. 分类、优先级、展示时长；默认有效期 24h/72h/7d；最大期限 PENDING（P01）。
4. 附件选择与上传（9/50MB/100MB）。
5. 修改、撤销、版本历史；旧版本确认保留。
6. 送达/展示/按版本首次确认/转告状态；首次确认者和转告操作。
7. 权限范围内的设备授权。
8. 模板（系统预置 + 教师自定义）可在后续子阶段实现。
9. 重要事件系统推送、托盘、异常提示；无审核入口。

### 验收标准

- 教师登录/多设备/注销。
- 有权限教师发布普通/重要/紧急通知，直接发布不审核。
- 修改保留历史；撤销权限按范围；越权被拒绝。
- 附件限制；状态同步；WiFi/断网恢复。
- UI 有加载/空/错误/无权限状态，无 AI 仪表盘模板感。

### 测试

- 登录/会话、发布/修改/撤销、附件、状态、权限、离线错误、托盘/推送。
- 多角色和范围场景。

### 依赖与并行

- 依赖阶段 2.1/2.2/2.4/2.5/2.6。
- 可在 A 类契约稳定后先做骨架/Mock；PENDING 参数不写死。

### Git

- `feat(teacher): add tauri shell and authentication`
- `feat(teacher): add notification composer`
- `feat(teacher): add attachments and status`
- `feat(teacher): add templates and tray notifications`

---

## 7. 阶段 5：集成测试与验收

### 目标

验证端到端主链路、权限边界、离线同步、设备更换、附件和安全要求。

### 输入

- 阶段 2 服务端可运行版本。
- 阶段 3 教室端、阶段 4 教师端可运行版本。
- 已冻结 A 类契约和测试环境。

### 输出

- 集成测试报告、缺陷清单和验收证据。
- 真实设备/网络测试记录。
- 心跳/版本/离线同步测试结果，以及 PENDING 参数补齐清单。

### 前置依赖

- 阶段 2 核心模块完成并通过各自阶段测试。
- 阶段 3/4 至少完成验收主链路所需功能。

### 并行

- 可按权限、离线、设备、附件、安全等测试域并行准备；共享测试环境和真实设备需协调，避免互相覆盖数据。

### 测试范围

1. 管理员初始化/建号 → 教师登录 → 发布 → 教室接收/展示 → 送达/展示事件 → 确认 → 转告 → 状态同步。
2. 多角色权限：系统/学校/年级管理员撤销范围；班主任/任课教师仅自己；越权 403；审计。
3. 多班级数据隔离（即使 V1 只有一个试点班）。
4. 网络异常：WS 丢消息、断线超过 60 秒、恢复、同步失败、重复/乱序、心跳 20 秒/丢失 3 次/退避 2/4/8/16/30 秒。
5. 离线缓存：继续展示、状态栏离线、不逐条提示过期、不伪造事件、恢复后按版本一致。
6. 设备更换/注销/重新配对、旧凭证失效、教师授权撤销/账号停用失效。
7. 图片上传：数量、单文件、总量、实际内容、下载授权；图片格式白名单 PENDING（Q06）。
8. 安全：密码哈希、登录限速、会话撤销、CSRF 适用性、权限校验、日志脱敏、文件上传、SQL 注入防护、XSS 转义/CSP。
9. 通知版本递增、旧版本确认保留、修改后教室端刷新、撤销后停止展示、历史保留。
10. 备份恢复演练；备份可迁移到另一台电脑。

### 验收标准

- 主链路真实执行，有记录和证据。
- 未通过项登记缺陷，不标记通过。
- 不存在客户端伪造服务端权威状态的路径。
- 不存在未授权的跨班级/跨学校数据访问。

### Git

- `test: add end-to-end notification lifecycle`
- `test: add permission and offline recovery suites`
- `fix: ...`（每个修复单独提交）

---

## 8. 阶段 6：试点部署

### 目标

在 Ubuntu 2C4G 试点服务器部署服务端、管理 WebUI（可延后）、数据库、Nginx、备份和监控。

### 输入

- 阶段 5 验收通过的版本。
- 部署文档、备份策略、服务器与域名/TLS 准备。

### 前置依赖

- 阶段 5 通过；管理员初始化流程和备份恢复演练已验证。

### 并行

- 部署脚本、运维文档和监控配置可并行准备；生产变更和数据库迁移必须串行并保留回滚点。

### 输出

- Nginx HTTPS/WSS 配置。
- systemd 服务。
- MySQL 初始化/迁移。
- 管理员 bootstrap 执行记录（不含密码）。
- 日志轮转、磁盘/流量监控、每日数据库 + 附件备份、备份迁移说明、恢复演练记录。
- 单 Uvicorn Worker + systemd 服务，异常自动重启。
- 部署、回滚、迁移文档。

### 验收标准

- 健康检查、登录、发布、教室接收、确认/转告、重连、撤销、审计可运行。
- HTTPS/WSS 生效；MySQL/1Panel 不暴露公网。
- 数据库和附件一起备份，备份在服务器之外且可迁移到另一台电脑；恢复演练通过。
- 日志无明文密码/token。
- 资源使用在 2C4G/40GB/300GB 范围内可观察。

### 测试

- 部署冒烟测试。
- 真实 Windows 教室/教师设备。
- 校内网络和外网各一次。
- 备份恢复、服务重启、Nginx 重载。

### Git

- 不把生产密钥/备份提交 Git。
- 部署脚本/文档单独提交；不包含真实凭据。

---

## 9. 并行开发与关键路径

```text
阶段 0 架构/契约
  ↓
阶段 1 工程基础（服务端 + 三个前端骨架）
  ↓
2.1 认证/会话 → 2.2 账号/权限 → 2.3 设备 → 2.4 通知 → 2.5 事件 → 2.6 同步/WS
                                              ↘ 2.7 审计/管理/运维
  ↓
阶段 3 教室端（依赖 2.3/2.4/2.5/2.6）
阶段 4 教师端（依赖 2.1/2.2/2.4/2.5/2.6）
  ↓
阶段 5 集成测试
  ↓
阶段 6 部署
```

- 阶段 3/4 的工程骨架可在对应 API 的 A 类契约冻结后并行准备；业务行为必须等待服务端契约和 PENDING 参数。
- 阶段 2 内部：2.7 附件/审计可与 2.3-2.6 部分并行；不得多个 Agent 同时修改同一文件/模块。
- PENDING 参数（最大有效期、二维码 TTL、会话参数、图片格式/排队、管理员剩余权限、备份参数）不得写死；可用配置或明确未实现返回，不能用假数据冒充完成。Q11/Q16/Q17 业务规则已确认。

## 10. 每阶段交付格式

每个阶段结束必须报告：

1. 目标与完成内容。
2. 修改/新增文件。
3. 实际执行的测试/构建/校验及结果。
4. 未完成事项和风险。
5. Git 分支。
6. Commit hash。
7. Push 状态（成功/失败/未执行及原因）。
8. 下一步建议。

不得声称执行未执行的测试，不得把“代码已生成”说成“功能已完成”。
