# WebSocket 事件契约（V1 架构稿）

> 状态：候选契约，尚未冻结。WebSocket 是实时提示通道，不是唯一一致性保障；断线后必须通过 HTTP 同步接口补齐。

## 1. 契约分类

| 标记 | 含义 |
|---|---|
| A | 已有明确业务规则支持，可冻结基础结构 |
| B | 候选设计，需确认 |
| C | 依赖 Q16、Q17、Q11 等未决问题，必须等待决策 |

本文所有事件均受分类约束；事件信封和鉴权流程属于 A/B，具体参数和修改/撤销语义属于 B/C。

## 2. 连接与鉴权

### 2.1 推荐流程

1. 客户端通过 HTTPS 调用 `POST /api/v1/auth/ws-ticket`（设备使用设备授权的等价票据接口）获取一次性、短时有效的 WS ticket。
2. 客户端建立 `wss://<host>/ws/v1` 连接。
3. 客户端首条消息发送 `auth`，不得把长期 token 放在 URL。
4. 服务端校验 ticket、客户端类型、会话/设备状态和班级范围；成功后发送 `auth.ok`。
5. 未认证连接不得接收业务事件；失败发送 `auth.error` 并关闭连接。
6. 连接建立后，客户端通过 HTTP 同步当前游标；WS 只发送增量提示。

> 认证方式为架构推荐（服务端不透明会话），最终参数待确认。HTTPS/WSS 只保护传输，不替代身份认证、会话校验和权限校验。

### 2.2 握手消息

客户端发送：

```json
{
  "type": "auth",
  "ticket": "one-time-ticket",
  "client": "classroom|teacher|admin-web",
  "client_version": "1.0.0",
  "last_cursor": 12345
}
```

服务端成功：

```json
{
  "type": "auth.ok",
  "connection_id": "uuid",
  "server_time": "2026-12-05T00:00:00Z",
  "heartbeat": {
    "mode": "candidate",
    "note": "Q16 未决，不固定间隔"
  }
}
```

服务端失败：

```json
{
  "type": "auth.error",
  "code": "WS_AUTH_FAILED",
  "message": "ticket invalid or expired",
  "request_id": "req-..."
}
```

- 客户端类型：`classroom`（教室设备）、`teacher`（教师桌面端）、`admin-web`（管理 WebUI，可后续实现）。
- 教室设备只能订阅自身绑定班级；教师只能订阅授权范围内班级；服务端必须校验，不得依赖客户端声明。
- ticket 一次性、短时有效；具体有效期待认证方案确认。
- 心跳参数见 Q16，不得在本文固定间隔/超时。

## 3. 事件信封

所有持久化业务事件使用统一信封：

```json
{
  "event_id": "01234567-89ab-cdef-0123-456789abcdef",
  "event_type": "notification.published",
  "schema_version": 1,
  "occurred_at": "2026-12-05T00:00:00Z",
  "cursor": 12345,
  "scope": {
    "class_id": 1,
    "device_id": "uuid-or-null"
  },
  "payload": {}
}
```

| 字段 | 必需 | 说明 |
|---|---|---|
| event_id | 是 | 全局唯一；客户端用于幂等去重 |
| event_type | 是 | 本文目录中的事件名 |
| schema_version | 是 | 事件结构版本 |
| occurred_at | 是 | 服务端事件发生时间，UTC |
| cursor | 持久化事件必需 | 单调同步游标；客户端用其补偿 |
| scope | 是 | 班级/设备范围；用于服务端过滤 |
| payload | 是 | 事件类型专属数据 |

传输帧：

```json
{
  "type": "event",
  "event": { }
}
```

服务端错误帧：

```json
{
  "type": "error",
  "error": {
    "code": "SYNC_REQUIRED",
    "message": "cursor expired",
    "request_id": "req-..."
  }
}
```

## 4. 投递语义

- 业务事件采用“至少一次”提示语义，客户端必须按 `event_id` 去重。
- 持久化事件写入服务端变更日志，可作为 HTTP 同步补偿来源；WebSocket 丢消息不影响最终一致。
- 非持久化事件（在线状态、心跳、临时错误）不保证补发。
- 客户端重连后必须使用 HTTP 增量同步；不得假设 WS 会重放所有历史。
- 客户端不得因为 WS 事件缺失而自行推断通知状态；服务端 HTTP 查询/同步是权威。
- 事件顺序以服务端 `cursor` 为准；客户端应检测游标缺口并触发同步。
- 离线期间发生的事件由 HTTP 同步补齐；Q17 决定修改/撤销的最终补偿语义，本文不提前冻结。
- 服务端可发送 `sync.required` 要求客户端执行全量/增量同步。

## 5. 事件目录

| 事件 | 发送方 | 接收方 | 持久化 | 重连补发 | 分类 |
|---|---|---|---|---|---|
| `device.online` | 服务端 | 教师/管理员 | 否/可选审计 | 否 | B-Q16 |
| `device.offline` | 服务端 | 教师/管理员 | 是（状态变化可审计） | 可通过状态查询 | B-Q16 |
| `notification.published` | 服务端 | 教室设备、授权教师 | 是 | 是（同步） | A |
| `notification.updated` | 服务端 | 教室设备、授权教师 | 是 | 是（同步） | C-Q17 |
| `notification.revoked` | 服务端 | 教室设备、授权教师 | 是 | 是（同步） | C-Q17 |
| `notification.delivered` | 服务端 | 授权教师 | 是（事件） | 是（同步） | A |
| `notification.displayed` | 服务端 | 授权教师 | 是（事件） | 是（同步） | A/B（设备上报语义待确认） |
| `notification.acknowledged` | 服务端 | 授权教师、教室设备 | 是（首次确认记录） | 是（同步） | A |
| `notification.forwarded` | 服务端 | 授权教师、教室设备 | 是（转告记录） | 是（同步） | A |
| `sync.required` | 服务端 | 客户端 | 否 | 是（重连后按需） | B |
| `system.service_status` | 服务端 | 教师/管理员 | 否/可选 | 否 | B |
| `system.error` | 服务端 | 客户端 | 否 | 否 | B |
| `heartbeat.ping` | 服务端 | 客户端 | 否 | 否 | C-Q16 |
| `heartbeat.pong` | 客户端 | 服务端 | 否 | 否 | C-Q16 |
| `device.authorization_changed` | 服务端 | 设备/教师 | 是 | 是 | B-Q11 |

> `docs/API_SPEC.md` 早期占位名 `notification.created`、`device.status_changed` 已由本文件事件目录取代（分别对应发布事件和设备在线/离线事件）。V1 不定义审核相关事件。

## 6. 事件定义

### 6.1 `device.online`

- 发送方：服务端。
- 接收方：该设备所属班级的授权教师/管理员。
- 触发条件：服务端判定设备在线（判定窗口/抖动处理待 Q16）。
- 必需字段：`event_id`、`event_type`、`schema_version`、`occurred_at`、`scope`。
- message 结构：

```json
{
  "event_id": "uuid",
  "event_type": "device.online",
  "schema_version": 1,
  "occurred_at": "2026-12-05T00:00:00Z",
  "scope": { "class_id": 1, "device_id": "uuid" },
  "payload": {
    "device_public_id": "uuid",
    "class_id": 1,
    "last_seen_at": "2026-12-05T00:00:00Z"
  }
}
```

- 鉴权：已认证教师/管理员，服务端按范围过滤。
- 幂等性：客户端按 `event_id`/设备状态去重。
- 重连后是否补发：不保证；客户端通过设备状态查询获取当前状态。
- 是否持久化：否；在线状态变化不应作为业务历史，必要时写审计。

### 6.2 `device.offline`

- 发送方：服务端。
- 接收方：该设备所属班级的授权教师/管理员。
- 触发条件：服务端按离线判定规则（60 秒阈值已知；容错窗口待 Q16）判定离线。
- 必需字段：信封 + 设备 public_id、class_id、last_seen_at。
- 鉴权：同 `device.online`。
- 幂等性：按 event_id/状态去重。
- 重连补发：WS 不保证；通过状态查询/同步获取。
- 持久化：可写审计/状态变化，不作为通知历史。

### 6.3 `notification.published`

- 发送方：服务端。
- 接收方：绑定班级的教室设备；有查看权限的教师。
- 触发条件：通知成功发布（立即或定时到达发布时间）。
- 必需字段：信封 + 通知摘要（id、title、priority、category、published_at、display_duration_seconds）。
- 完整内容获取：客户端收到事件后应通过 HTTP 通知详情/同步接口获取权威内容；事件 payload 可包含摘要，不得依赖其完整性。
- 鉴权：教室设备限本班；教师限授权范围。
- 幂等性：客户端按 event_id + notification_id 去重。
- 重连补发：是，通过 HTTP 同步；WS 可重发最近事件但不保证。
- 持久化：是，写变更日志。
- 分类：A；展示时长字段 A，紧急结束 Q02 不在此事件中表达。

### 6.4 `notification.updated`

- 发送方：服务端。
- 接收方：本班设备、授权教师。
- 触发条件：已发布通知被修改并成功保存。
- 必需字段：信封 + notification_id、变更摘要、当前 `row_version`。
- **Q17 未定**：是否立即同步、已展示通知如何更新、确认/转告是否保留、是否产生业务版本号、事件与版本如何关联。payload 中的 `revision_id` 为候选字段，不得据此冻结客户端行为。
- 鉴权：同通知范围。
- 幂等性：按 event_id + notification_id + row_version 去重/排序，但版本语义待 Q17。
- 重连补发：通过 HTTP 同步；WS 补偿规则待 Q17。
- 持久化：是。
- 分类：C-Q17。

候选 payload：

```json
{
  "event_id": "uuid",
  "event_type": "notification.updated",
  "schema_version": 1,
  "occurred_at": "2026-12-05T00:00:00Z",
  "cursor": 12346,
  "scope": { "class_id": 1, "device_id": "uuid-or-null" },
  "payload": {
    "notification_id": 100,
    "row_version": 3,
    "revision_id": 12,
    "changed_fields": ["title", "body"],
    "sync_semantics": "pending-Q17"
  }
}
```

### 6.5 `notification.revoked`

- 发送方：服务端。
- 接收方：本班设备、授权教师。
- 触发条件：撤销权限校验通过并成功撤销。
- 必需字段：信封 + notification_id、revoked_at、revoked_by（脱敏/公开范围待定）。
- **Q17 未定**：教室端是否立即移除展示、历史如何保留、离线补偿如何处理。
- 鉴权：服务端已校验撤销范围；WS 不重新授予权限。
- 幂等性：按 event_id + notification_id 去重；重复撤销返回既有状态。
- 重连补发：HTTP 同步；WS 不保证。
- 持久化：是。
- 分类：C-Q17。

### 6.6 `notification.delivered`

- 发送方：服务端。
- 接收方：授权教师。
- 触发条件：设备成功接收/确认送达（具体以服务端事件定义为准）。
- 必需字段：信封 + notification_id、device_public_id、delivered_at。
- 鉴权：教师范围过滤。
- 幂等性：按 event_id/事件记录去重。
- 重连补发：是，通过同步。
- 持久化：是，`notification_events`。
- 分类：A；设备上报接口语义仍需与 Q17 版本关联分开。

### 6.7 `notification.displayed`

- 发送方：服务端。
- 接收方：授权教师。
- 触发条件：设备上报已展示并经服务端记录。
- 必需字段：信封 + notification_id、device_public_id、displayed_at。
- 鉴权：教师范围过滤。
- 幂等性：按 idempotency_key/event_id 去重。
- 重连补发：是，通过同步。
- 持久化：是。
- 分类：A/B；设备上报已展示事件是否允许仍待权限确认（PERMISSIONS 冻结项）。

### 6.8 `notification.acknowledged`

- 发送方：服务端。
- 接收方：授权教师、本班设备（是否需要设备提示待确认）。
- 触发条件：首次确认成功（数据库唯一约束保证只有一个成功者）。
- 必需字段：信封 + notification_id、first_confirmer_teacher_id（公开范围待定）、confirmed_at。
- 鉴权：范围过滤；不包含教师敏感信息，除非产品确认。
- 幂等性：按 event_id + notification_id 去重；重复确认返回 409。
- 重连补发：是，通过同步。
- 持久化：是，`notification_acknowledgements` + event。
- 分类：A。

### 6.9 `notification.forwarded`

- 发送方：服务端。
- 接收方：授权教师、本班设备（是否展示待确认）。
- 触发条件：首次确认者成功转告。
- 必需字段：信封 + notification_id、first_confirmer_teacher_id、forwarded_at。
- 鉴权：范围过滤。
- 幂等性：按 event_id + notification_id + 操作幂等键去重。
- 重连补发：是。
- 持久化：是。
- 分类：A。

### 6.10 `sync.required`

- 发送方：服务端。
- 接收方：客户端。
- 触发条件：服务端判定客户端游标过期、事件缺口、权限/班级绑定变化，或需要主动刷新。
- 必需字段：信封 + reason、current_cursor（如可用）。
- 鉴权：已认证连接；服务端只向有权客户端发送。
- 幂等性：可重复发送；客户端执行同步后不再重复触发。
- 重连补发：是（重连时服务端可要求同步）。
- 持久化：否。
- 分类：B。

### 6.11 `system.service_status`

- 发送方：服务端。
- 接收方：教师/管理员（设备是否接收待确认）。
- 触发条件：服务维护、依赖降级、备份/服务状态变化。
- 必需字段：信封 + status、component、message。
- 鉴权：管理员/授权教师。
- 幂等性：按 event_id 去重。
- 重连补发：否；状态通过健康/管理接口查询。
- 持久化：否，必要时写审计。
- 分类：B。

### 6.12 `system.error`

- 发送方：服务端。
- 接收方：特定客户端/连接。
- 触发条件：消息格式错误、权限错误、内部错误、限流。
- 必需字段：type=error + code、message、request_id；不需要业务 event 信封。
- 鉴权：仅发送给已认证连接；认证前错误使用握手错误。
- 幂等性：不适用。
- 重连补发：否。
- 持久化：否；服务端错误日志可记录 request_id，不含敏感数据。
- 分类：B。

### 6.13 `heartbeat.ping` / `heartbeat.pong`

- 发送方：服务端 ping；客户端 pong。
- 接收方：对端。
- 触发条件：连接保活；具体间隔、超时、丢失次数、容错窗口待 Q16。
- 必需字段：type、nonce、server_time（ping）；type、nonce（pong）。
- 鉴权：仅已认证连接。
- 幂等性：按 nonce。
- 重连补发：否。
- 持久化：否。
- 分类：C-Q16；**不得固定间隔或超时数值**。

### 6.14 `device.authorization_changed`

- 发送方：服务端。
- 接收方：设备、相关教师。
- 触发条件：教师设备授权新增/撤销/过期（Q11 未定）。
- 必需字段：device_public_id、teacher_user_id、status、changed_at。
- 鉴权：范围过滤。
- 幂等性：按 event_id/授权记录版本。
- 重连补发：是，通过同步。
- 持久化：是。
- 分类：B-Q11；不得据此冻结任课教师能力和有效期。

## 7. 客户端处理要求

- 收到事件后先校验 `schema_version`，未知版本记录并请求同步，不得崩溃。
- 按 `event_id` 去重；持久化事件按 `cursor` 检测缺口。
- 事件携带的 payload 只是提示/摘要；通知正文、附件和权威状态通过 HTTP 获取。
- 离线时继续展示缓存；状态栏显示离线；不得逐条提示过期；不得伪造服务端事件。
- 同步失败保留缓存；恢复后再次同步；服务端数据覆盖客户端缓存。
- WebSocket 断开后按 Q16 待定策略重连；不得自行固定退避参数。
- 任何审核相关事件在 V1 不得发送/展示；未来启用审核时另行版本化。

## 8. 服务端实现约束

- 连接注册表在 V1 单进程内维护；若未来多进程，必须引入跨进程广播方案，不能假设进程内广播可用。
- 事件写入与业务事务的边界：通知发布/修改/撤销成功提交后写变更日志并广播；不得在事务未提交时广播成功。
- 广播失败不回滚业务事务；客户端通过 HTTP 同步补偿。
- 事件 ID 全局唯一；游标单调递增；按班级隔离。
- 不得在 WS 事件中发送密码、token、设备凭证、完整审计前后快照。
- 所有订阅按服务端计算的授权范围过滤，不接受客户端任意指定班级。

## 9. 跨文档同步状态

已完成：

- `docs/API_SPEC.md` 的 WebSocket 事件列表已更新为本文事件目录；早期占位名不再作为契约。
- `docs/ERD.md` 已包含 `sync_changes`、`notification_events` 和 Q17 候选边界。
- `docs/TEST_PLAN.md` 已保留 Q16/Q17 测试占位。
- `docs/DECISIONS.md` ADR-007、ADR-013、ADR-014、ADR-017 已记录实时/同步边界。

仍需在后续实现阶段处理：

- 认证 ticket 的具体 TTL、心跳参数（Q16）、修改/撤销同步语义（Q17）。
- 事件 payload 的最终 schema 版本化和客户端兼容策略。

V1 不生成审核事件；Q11/Q16/Q17 未决部分保持候选状态。
