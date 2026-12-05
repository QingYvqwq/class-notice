# Android 教师端 API 契约审计

审计基准：`contracts/openapi.yaml` 0.4.0-phase4、`contracts/websocket-events.md`、服务端实际实现。

## 1. 已确认可直接复用

| 能力 | 契约 | 状态 |
|---|---|---|
| 登录 | `POST /api/v1/auth/login`，`client_type=desktop_teacher` | CONFIRMED |
| 当前用户 | `GET /api/v1/auth/me` | CONFIRMED |
| 角色与范围 | 登录/`me` 响应中的 `roles[].scopes` | CONFIRMED |
| 班级列表 | `GET /api/v1/classes` | CONFIRMED |
| 会话注销 | `POST /api/v1/auth/logout` | CONFIRMED |
| 修改密码 | `PATCH /api/v1/auth/password` | CONFIRMED |
| 通知列表 | `GET /api/v1/notifications?class_id&status&priority&include_revoked&cursor&limit` | CONFIRMED |
| 通知详情 | `GET /api/v1/notifications/{id}` | CONFIRMED |
| 创建草稿 | `POST /api/v1/notifications` | CONFIRMED |
| 修改/版本递增 | `PATCH /api/v1/notifications/{id}` | CONFIRMED |
| 发布/定时发布 | `POST /api/v1/notifications/{id}/publish` | CONFIRMED |
| 撤销 | `POST /api/v1/notifications/{id}/revoke` | CONFIRMED |
| 确认 | `POST /api/v1/notifications/{id}/acknowledge` + `Idempotency-Key` | CONFIRMED |
| 转告 | `POST /api/v1/notifications/{id}/forward` + `Idempotency-Key` | CONFIRMED |
| 版本历史 | `GET /api/v1/notifications/{id}/history` | CONFIRMED |
| 状态与时间线 | `GET /api/v1/notifications/{id}/status` | CONFIRMED |
| 附件上传 | `POST /api/v1/attachments`（multipart，9/50MB/100MB） | CONFIRMED |
| 附件元数据/下载 | `GET /api/v1/attachments/{id}`、`/content`（Bearer） | CONFIRMED |
| 首次绑定设备 | `POST /api/v1/device-enrollments/{id}/bind`，班主任权限 | CONFIRMED |
| 教师扫码授权 | `POST /api/v1/device-enrollments/{id}/grant-teacher` | CONFIRMED |
| WS 票据 | `POST /api/v1/auth/ws-ticket` | CONFIRMED |
| WebSocket | `WS /ws/v1`，首帧 `auth`，事件信封 | CONFIRMED |

阶段 1 已接入：登录、`me`、`classes`、改密、注销。其余为后续阶段。

## 2. 客户端调用注意

1. 所有桌面/Android 会话使用 `Authorization: Bearer <access_token>`；不使用 Cookie/CSRF。
2. 通知列表接口的 `limit` 最大 100；分页使用响应中的 `page.next_cursor`。
3. 写事件接口必须提供唯一的 `Idempotency-Key`，重试时复用同一键。
4. 发布后每次修改递增版本；确认/转告必须关联通知版本。
5. 附件上传先创建草稿，再上传，再发布；服务端验证文件实际内容。
6. WebSocket 必须使用服务端返回的 `ws_url`；生产必须为 `wss://`；断线后使用 HTTP 同步补偿，不能假设 WS 重放。
7. API 错误统一解析 `code/message/request_id`；401 表示会话失效，客户端必须清除本地凭证。
8. 服务端权限是最终权威；客户端隐藏按钮不能代替服务端 403/401 校验。

## 3. 发现的契约差异

| 差异 | 影响 | 当前处理 | 建议 |
|---|---|---|---|
| 通知响应只有 `created_by`，没有发布者显示名 | Android 详情/列表无法直接显示教师姓名 | 阶段 2 暂显示用户 ID 或使用服务端状态/管理员数据；不伪造姓名 | 若产品要求发布者姓名，扩展 `Notification` 增加 `created_by_name` 并更新契约/测试 |
| 通知响应只有 `class_id`，没有 `class_name` | 列表/详情显示班级需要映射 | 阶段 1 已用 `/classes` 返回的班级映射 | 多班级时继续客户端映射；无需强制后端扩展 |
| 无 Android 后台推送端点 | APP 进程停止后无法收到实时事件 | 本轮不做后台推送，不接入第三方 | 后续单独评估 FCM/厂商推送成本、隐私和运维 |
| 二维码 TTL PENDING（P02） | 客户端不能写死二维码有效时间 | 显示服务端返回/界面提示；不自行判断 | 由开发者确认 TTL 后补充显示和测试 |
| 最大有效期 PENDING（P01） | Android 不能提供自定义最大有效期 | 仅使用默认有效期/服务端拒绝 | 确认后接入 |
| 无移动端专用 API | 无 | 复用 RPC 风格 REST 契约 | 保持契约统一，避免另建一套 |

## 4. 阶段 2 建议

- 先接入通知列表/详情/筛选/分页，使用真实 API，不引入本地假数据。
- 若需要发布者姓名，先提出最小契约扩展并获得确认，再修改 OpenAPI、服务端测试和 Android 客户端。
- WebSocket 实时同步在通知列表可用后接入；后台推送单独提交方案。
- 附件下载需要携带 Bearer；不要用无认证直链。
