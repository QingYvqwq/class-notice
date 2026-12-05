# 数据库设计准备稿

详细数据模型、字段字典、约束和索引见 `docs/ERD.md`；本文件保留数据库设计的高层准备说明。

本文件不是最终迁移。架构阶段已输出 ERD 草案，当前仓库尚无数据库结构或迁移文件，本文内容不代表已经实现。所有结构变更仍须通过 Alembic。

## 建议核心实体
- users：教师账号
- roles：角色定义
- user_roles：账号与角色关联
- permission_scopes：角色授权范围
- schools：学校（扩展预留）
- grades：年级（扩展预留）
- classes：班级；包含当前班主任关系（管理员可调整）
- classroom_devices：教室设备
- device_teacher_grants：教师设备授权（查看/确认/转告；不包含设备管理）
- notifications：通知主表；包含当前版本号
- notification_revisions：通知版本历史（每个版本完整快照）
- notification_reviews：审核记录（预留；V1 不启用）
- notification_events：送达、展示、确认、转告等事件
- notification_attachments：附件元数据
- sessions：登录会话（服务端不透明会话已确认；WebUI 系统管理员有期限，其他账号不自动到期；TTL PENDING）
- audit_logs：审计日志
- sync_cursors：同步游标/版本
- system_settings：系统配置

## 设计要求
- 主键策略统一。
- 时间统一存 UTC，客户端按本地时区显示。
- 关键表有 created_at、updated_at。
- 通知历史永久保留；撤销使用状态/时间记录，不物理删除通知、事件、确认/转告记录和已发布附件。
- 审计日志与通知事件区分。
- 附件二进制不入 MySQL；使用服务端本地文件系统，数据库只存元数据和存储标识。
- 设备令牌只存安全摘要或采用安全凭证方案，不明文保存长期秘密。
- 索引必须覆盖班级通知列表、状态查询、事件时间线、同步游标。
- 审核能力预留：通知状态可保留待审核扩展，审核记录表为后续预留；V1 不得写入待审核通知或审核记录，也不得让 V1 出现无法处理的待审核状态。
- 撤销范围：通知必须能解析出学校/年级/班级归属；permission_scopes 需支持全局、学校、年级、班级范围；索引需覆盖按授权范围撤销查询。
- 通知版本：首次发布版本 1，每次修改递增；notification_revisions 保存完整版本快照；事件、确认、转告关联 notification_version。
- 首次确认唯一约束为 `UNIQUE(notification_id, notification_version)`，不是仅按 notification_id 唯一。
- audit_logs 需记录操作者、角色/授权范围、通知归属范围、操作结果。
- 所有结构变更使用 Alembic。
- 必须考虑唯一约束：一个班级最多一个有效教室设备绑定。
