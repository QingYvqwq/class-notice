# API 契约（占位与设计要求）

本文件是契约设计入口，不是可供客户端直接编码的最终 API。

## 规则
- 最终以服务端生成并审阅的 OpenAPI 规范为准。
- 所有成功/失败响应结构统一。
- 所有时间戳格式统一（建议 ISO 8601 UTC）。
- 分页格式统一。
- 错误码稳定且有文档。
- 客户端不得依赖数据库字段细节。
- API 变更必须更新契约版本和兼容说明。

## 需要定义的 API 组
1. Auth：登录、登出、刷新会话、修改密码
2. Users：用户查询与管理
3. Classes：班级信息
4. Devices：设备配对、绑定、解绑、心跳、设备状态
5. Notifications：创建、查询、编辑、发布、定时、撤销
6. Events：送达、展示、确认、转告
7. Attachments：上传初始化/上传/完成/下载
8. Sync：增量同步、全量修复、游标
9. Admin：系统设置、审计、备份状态
10. Health：健康检查

## WebSocket 事件
至少设计：
- notification.created
- notification.updated
- notification.revoked
- notification.delivered
- notification.displayed
- notification.acknowledged
- notification.forwarded
- device.status_changed
- system.service_status

每个事件必须定义 event_id、event_type、occurred_at、schema_version、payload。需要定义重连后的补偿同步机制；不能假设 WebSocket 消息必达。
