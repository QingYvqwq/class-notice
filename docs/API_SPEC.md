# API 契约（入口与设计要求）

REST 详细契约见 `contracts/openapi.yaml`，WebSocket 事件契约见 `contracts/websocket-events.md`。本文件保留 API 设计规则和分组说明。

OpenAPI 文件使用 `x-decision-status` 标注 A/B/C 类契约；B/C 类不得被客户端当作最终行为实现。

## 规则
- 最终以服务端生成并审阅的 OpenAPI 规范为准。
- 所有成功/失败响应结构统一。
- 所有时间戳格式统一（建议 ISO 8601 UTC）。
- 分页格式统一。
- 错误码稳定且有文档。
- 客户端不得依赖数据库字段细节。
- 所有权限由服务端校验；客户端隐藏或省略入口不作为授权依据。
- V1 不提供审核操作 API；未来启用审核时再定义，当前不得暴露审核入口。
- 撤销接口必须按系统/学校/年级/班级范围和通知归属校验，越权请求返回 403。
- HTTPS/WSS 仅保护传输，不替代身份认证、会话校验和权限校验。
- 认证/会话推荐使用服务端不透明会话（WebUI Cookie + 桌面 Bearer），最终参数待用户确认；见 `docs/DECISIONS.md` ADR-008。`.env.example` 中的 `JWT_ISSUER` 仅为占位，不作为方案依据。
- API 变更必须更新 `contracts/openapi.yaml`、契约版本和兼容说明。
- 管理员初始化使用本地 CLI + 受保护管理 API；不得开放公网无保护初始化接口。
- 通知历史永久保留；撤销不是删除，历史查询只读。

## 需要定义的 API 组
1. Auth：登录、登出、刷新会话、修改密码；推荐服务端不透明会话，最终参数待用户确认
2. Users：用户查询与管理
3. Classes：班级信息
4. Devices：设备配对、绑定、解绑、心跳、设备状态；心跳参数待 Q16
5. Notifications：创建、查询、编辑、发布、定时、撤销；V1 无审核端点，审核能力仅预留
6. Events：送达、展示、确认、转告；服务端校验事件来源，离线客户端不得伪造
7. Attachments：上传初始化/上传/完成/下载
8. Sync：增量同步、全量修复、游标；离线缓存继续展示，恢复后同步，失败不破坏本地缓存
9. Admin：系统设置、审计、备份状态
10. Health：健康检查

## WebSocket 事件

详细事件结构、鉴权、幂等、补发和持久化语义见 `contracts/websocket-events.md`。

事件目录至少包括：

- `notification.published`
- `notification.updated`
- `notification.revoked`
- `notification.delivered`
- `notification.displayed`
- `notification.acknowledged`
- `notification.forwarded`
- `device.online`
- `device.offline`
- `device.authorization_changed`（Q11 候选）
- `sync.required`
- `system.service_status`
- `system.error`
- `heartbeat.ping` / `heartbeat.pong`（Q16 候选）

每个事件必须定义 event_id、event_type、occurred_at、schema_version、cursor（持久化事件）、payload。需要定义重连后的补偿同步机制；不能假设 WebSocket 消息必达。

V1 不启用审核，不定义、不发送审核相关事件；未来启用审核时新增并版本化。

`notification.updated`/`notification.revoked` 对已送达通知的同步、重新展示、原确认/转告记录保留及通知版本关联语义待 Q17；V1 契约不得自行固定。Q16 心跳参数同样不得提前冻结。
