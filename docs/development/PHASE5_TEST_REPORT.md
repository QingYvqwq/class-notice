# 阶段 5 集成测试与验收报告

- 日期：2026-12-05
- 分支：`feature/phase-5-integration`
- 环境：Windows 11 Pro、Python 3.14（`server/.venv`）、Node.js 24、Rust 1.100.1、MSVC Build Tools 2022、WebView2、Microsoft Edge
- 数据库：SQLite 自动化测试库；MySQL 8.4.9 便携实例 `127.0.0.1:3307`
- 验收方式：本机 Tauri/浏览器 + 网络模拟（用户已确认，不冒充真实教室大屏和校园网络）

## 1. 结论

主链路、权限隔离、MySQL 迁移、备份恢复和本机离线恢复测试通过。阶段 5 **不能**标记为生产环境验收完成：真实教室硬件、校园网络、摄像头/Windows 通知、HTTPS/WSS 和生产备份仍未验证。

## 2. 自动化结果

| 项目 | 命令/证据 | 结果 |
|---|---|---|
| 服务端全量测试（SQLite） | `server/.venv/Scripts/python.exe -m pytest -q` | **38 passed** |
| 服务端全量测试（MySQL） | `CLASS_NOTICE_TEST_MYSQL_URL=... pytest -q` | **38 passed** |
| MySQL 迁移 | `alembic upgrade head` / `downgrade base` / `upgrade head` | 通过 |
| SQLite 迁移 | 同上 | 通过 |
| 备份/恢复（MySQL+附件） | `app.cli.backup` / `app.cli.restore` | 通过，见 §4 |
| 教师端单元测试 | `teacher-desktop: npm test` | **23 passed** |
| 教室端单元测试 | `classroom-desktop: npm test` | **21 passed** |
| 教师端/教室端构建 | `npm run build`（E2E 运行器自动执行） | 通过 |
| 端到端主链路 | `e2e: npm test` | **1 passed**（约 21 秒） |
| OpenAPI 契约 | Redocly lint | valid，保留 4 个既有 warning |
| Tauri 桌面壳 | `tauri build --no-bundle`、启动/关闭到托盘 | 阶段 4 已验证；本轮未重新编译 |

新增自动化覆盖：

- 跨班级隔离：A 班教师读取/确认/转告/撤销/发布 B 班通知均 403。
- 学校管理员、年级管理员按范围撤销；班主任/任课教师不能撤销他人通知；审计记录存在。
- 移除角色范围后权限立即失效；停用账号后旧会话立即 401。
- 附件第 10 张被拒绝（`TOO_MANY_FILES`）。
- 设备注销后，该设备产生的任课教师授权立即失效。
- 备份清单 SHA-256 校验；篡改备份被拒绝；非空目标需要 `--force`。
- E2E 离线重载后继续显示缓存、状态栏离线，并通过服务端状态接口确认送达/展示次数未增加（不伪造离线事件）。

## 3. 端到端主链路证据

`e2e/tests/notification-lifecycle.spec.ts` 使用真实 FastAPI 服务和系统 Edge，覆盖：

1. 管理员 API 创建教师、教室设备，绑定班级并发布重要通知。
2. 教室端接收通知并上报送达/展示。
3. 教师端首次登录强制改密，查看服务端状态。
4. 教师确认、转告，状态时间线刷新。
5. 中断教室端 API 访问并重载：继续展示缓存、显示离线提示；服务端事件计数保持不变；恢复后重新联网。
6. 教室端生成教师授权二维码，教师端粘贴授权并成功获得班级授权。
7. 教师端应用系统模板并保存本机自定义模板。
8. 设备撤销、班主任更换后，教师端重新绑定新教室设备。

运行器位置：`e2e/run.mjs`。它会初始化临时 SQLite 数据库、构建并启动两端预览和 API，测试结束后终止进程。运行产物不提交 Git。

## 4. MySQL 与备份恢复演练

- 使用 MySQL 8.4.9 压缩包在 `127.0.0.1:3307` 启动，独立测试库 `class_notice_test`。
- Alembic 首次升级 8 个迁移成功；回滚到 base 再升级成功。
- 演练数据：1 条已发布通知、管理员账号、1 个 PNG 附件（68 字节）。
- 备份产物：`database.sql`（43 KB）、`attachments.tar.gz`、`manifest.json`（含 SHA-256 和脱敏 URL）。
- 恢复到独立库 `class_notice_restore` 和独立附件目录后验证：
  - 通知标题、管理员用户名、附件元数据一致。
  - 源附件与恢复附件文件名和 SHA-256 一致。
- 未验证：异地备份、加密备份、保留周期、生产服务器恢复。Q08 仍 PENDING。

## 5. 本阶段发现并修复的缺陷

1. **MySQL 迁移无法回滚**：多个 downgrade 先删除被外键依赖的索引，MySQL 报 1553。修复为直接删除表（由表删除索引），SQLite/MySQL 回滚均通过。
2. **MySQL 测试读取陈旧快照**：测试 fixture 的长事务在 MySQL 默认 REPEATABLE READ 下看不到 API 提交。仅测试环境改用 READ COMMITTED；生产请求会话行为不变。
3. **状态时间线在同一秒内乱序**：MySQL DATETIME 默认秒精度导致按时间排序失效。改为按持久化事件 ID 排序。
4. **设备注销后教师授权仍生效**：注销/重新配对设备时未撤销 `device_teacher_grants`。已在注销和重新配对流程中撤销有效授权并补充回归测试。
5. **备份 SQLite 连接未关闭**：Windows 下临时文件被占用。改为显式关闭 sqlite3 连接。

## 6. 未通过或未验证项

| 项目 | 状态 | 说明 |
|---|---|---|
| 真实教室大屏/低配教师机 | 未执行 | 无真实硬件；使用本地 Edge/Tauri |
| 校内网络/外网真实切换 | 未执行 | 使用 Playwright 路由中断模拟离线 |
| 超过 60 秒真实断网与心跳丢包 | 部分覆盖 | 服务端离线巡检测试通过；真实网络时序未测 |
| 摄像头扫码 | 未执行 | 自动化无摄像头；粘贴授权和解析已测 |
| Windows 系统通知弹窗 | 未人工验收 | 插件已编译，权限/Toast 需目标机确认 |
| 附件 50 MB/单次 100 MB 边界 | 未执行 | 数量/伪造内容已测 |
| 图片完整解码/恶意图片扫描 | 未执行 | 当前仅签名与尺寸校验；Q06 PENDING |
| HTTPS/WSS/Nginx/systemd | 未执行 | 阶段 6 |
| 异地/加密备份、保留周期 | 未执行 | Q08 PENDING |
| 管理 WebUI | 未实现 | 当前仅骨架；不影响本次核心链路 |
| 性能/并发压测 | 未执行 | 仅功能级并发唯一性测试 |
| P01/P02/P03/P04/P05/P06/P07/Q03/Q09/Q14/Q15 | PENDING | 未确认前不写死、不据此判定通过 |

## 7. 残余风险

- 服务端部分旧接口的时间字段仍可能不带时区后缀；客户端按 UTC 兼容，服务端序列化应后续统一。
- Tauri 生产 CSP 当前为 `null`，浏览器开发模式回退使用 localStorage/IndexedDB，均不能代表生产安全配置。
- 单进程内存 WebSocket 注册表不支持多实例；V1 按要求使用单 Uvicorn worker。
- 真实校园网络的延迟、丢包、DNS/代理和 Windows 防火墙行为未知。

## 8. 验收判断

- 可进入阶段 6 的准备工作：主链路、权限边界、MySQL 迁移和备份恢复具备可重复证据。
- 不可宣称“生产验收通过”：真实设备/网络、生产部署、备份异地化和 PENDING 业务参数仍未闭环。
- 未通过项已登记，不得在 PR 或交付报告中标记为通过。
