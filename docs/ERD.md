# 数据模型与 ERD（V1 架构稿）

> 状态：架构设计稿，尚未实现。本文定义建议的数据结构、约束和待决策边界，不是已执行的数据库迁移。

## 1. 设计原则

- 服务端 MySQL 是唯一权威业务数据源；客户端 SQLite 只保存所属班级的缓存和同步游标。
- 主键使用 `BIGINT` 自增；设备对外使用不可枚举的 `public_id`。时间统一存 UTC。
- 通知历史永久保留。撤销是状态变化，不是物理删除。
- 审计日志追加写入，不随用户、班级、通知等业务数据删除。
- 不保存学生个人信息，不保存学生阅读记录；确认只表示教师确认，不代表学生已知晓。
- 密码、会话 token、设备凭证、配对码只保存安全摘要，不明文保存。
- 一个班级最多一个有效教室设备绑定；一台设备最多属于一个班级。数据库唯一约束与事务共同保证，客户端检查不算授权依据。
- 权限范围必须能表达全局、学校、年级、班级；多角色按有效授权合并。
- 所有业务表包含 `created_at`、`updated_at`；需要历史审计的动作另写审计日志。
- 不为了未来功能提前拆分微服务或引入复杂组织树。

## 2. 契约分类标记

| 标记 | 含义 |
|---|---|
| A | 已有明确业务规则支持，可作为冻结基础 |
| B | 可形成候选设计，需产品/架构确认后才能冻结 |
| C | 依赖 Q16、Q17 或其他未决问题，必须等待决策 |

## 3. ER 图

```mermaid
erDiagram
    SCHOOLS ||--o{ GRADES : contains
    SCHOOLS ||--o{ CLASSES : owns
    GRADES ||--o{ CLASSES : contains
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : granted
    ROLES ||--o{ ROLE_PERMISSIONS : has
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : included_in
    USER_ROLES ||--o{ PERMISSION_SCOPES : constrained_by
    USERS ||--o{ SESSIONS : has
    USERS ||--o{ NOTIFICATIONS : creates
    CLASSES ||--o{ NOTIFICATIONS : owns
    CLASSES ||--o| CLASSROOM_DEVICES : active_device
    CLASSROOM_DEVICES ||--o{ DEVICE_CREDENTIALS : has
    CLASSROOM_DEVICES ||--o{ DEVICE_BINDING_EVENTS : records
    CLASSROOM_DEVICES ||--o{ DEVICE_TEACHER_GRANTS : grants
    USERS ||--o{ DEVICE_TEACHER_GRANTS : receives
    CLASSES ||--o{ DEVICE_TEACHER_GRANTS : scopes
    CLASSROOM_DEVICES ||--o{ DEVICE_PAIRING_CODES : enrolls
    CLASSES ||--o{ DEVICE_PAIRING_CODES : binds
    CLASSROOM_DEVICES ||--o{ SYNC_CURSORS : maintains
    CLASSES ||--o{ SYNC_CHANGES : emits
    NOTIFICATIONS ||--o{ NOTIFICATION_REVISIONS : has
    NOTIFICATIONS ||--o{ NOTIFICATION_ATTACHMENTS : has
    NOTIFICATIONS ||--o{ NOTIFICATION_EVENTS : emits
    NOTIFICATIONS ||--o| NOTIFICATION_ACKNOWLEDGEMENTS : first_ack
    NOTIFICATIONS ||--o{ NOTIFICATION_FORWARDS : forwards
    NOTIFICATIONS ||--o{ NOTIFICATION_REVIEWS : reserved_reviews

    SCHOOLS {
        bigint id PK
        varchar code UK
        varchar name
        varchar status
        datetime created_at
        datetime updated_at
    }
    GRADES {
        bigint id PK
        bigint school_id FK
        varchar name
        varchar status
        datetime created_at
        datetime updated_at
    }
    CLASSES {
        bigint id PK
        bigint school_id FK
        bigint grade_id FK
        varchar name
        varchar status
        datetime created_at
        datetime updated_at
    }
    USERS {
        bigint id PK
        varchar username UK
        varchar password_hash
        varchar display_name
        varchar status
        boolean must_change_password
        datetime last_login_at
        datetime created_at
        datetime updated_at
    }
    ROLES {
        bigint id PK
        varchar code UK
        varchar name
        boolean is_system
    }
    PERMISSIONS {
        bigint id PK
        varchar code UK
        varchar description
    }
    USER_ROLES {
        bigint id PK
        bigint user_id FK
        bigint role_id FK
        bigint assigned_by FK
        datetime assigned_at
        datetime revoked_at
    }
    ROLE_PERMISSIONS {
        bigint role_id FK
        bigint permission_id FK
    }
    PERMISSION_SCOPES {
        bigint id PK
        bigint user_role_id FK
        varchar scope_type
        bigint school_id FK
        bigint grade_id FK
        bigint class_id FK
        datetime created_at
    }
    SESSIONS {
        bigint id PK
        bigint user_id FK
        char token_hash UK
        varchar status
        datetime created_at
        datetime expires_at
        datetime revoked_at
        datetime last_seen_at
    }
    CLASSROOM_DEVICES {
        bigint id PK
        char public_id UK
        bigint class_id FK
        varchar status
        varchar label
        datetime bound_at
        datetime revoked_at
        datetime last_seen_at
        datetime created_at
        datetime updated_at
    }
    DEVICE_CREDENTIALS {
        bigint id PK
        bigint device_id FK
        char token_hash UK
        int credential_version
        varchar status
        datetime created_at
        datetime expires_at
        datetime revoked_at
    }
    DEVICE_BINDING_EVENTS {
        bigint id PK
        bigint device_id FK
        bigint class_id FK
        varchar event_type
        bigint actor_user_id FK
        datetime occurred_at
        json details
    }
    DEVICE_TEACHER_GRANTS {
        bigint id PK
        bigint device_id FK
        bigint class_id FK
        bigint teacher_user_id FK
        datetime granted_at
        datetime expires_at
        datetime revoked_at
    }
    DEVICE_PAIRING_CODES {
        bigint id PK
        char code_hash UK
        varchar purpose
        bigint class_id FK
        bigint device_id FK
        datetime expires_at
        datetime used_at
    }
    SYNC_CURSORS {
        bigint id PK
        bigint device_id FK
        bigint class_id FK
        bigint cursor
        datetime updated_at
    }
    SYNC_CHANGES {
        bigint id PK
        bigint class_id FK
        varchar entity_type
        bigint entity_id
        varchar operation
        datetime occurred_at
    }
    NOTIFICATIONS {
        bigint id PK
        bigint class_id FK
        bigint school_id FK
        bigint grade_id FK
        bigint created_by FK
        varchar title
        text body
        varchar category
        varchar priority
        varchar status
        datetime published_at
        datetime revoked_at
        int display_duration_seconds
        datetime created_at
        datetime updated_at
    }
    NOTIFICATION_REVISIONS {
        bigint id PK
        bigint notification_id FK
        int revision_no
        varchar title
        text body
        varchar category
        varchar priority
        datetime created_at
    }
    NOTIFICATION_ATTACHMENTS {
        bigint id PK
        bigint notification_id FK
        bigint revision_id FK
        varchar storage_key UK
        varchar original_filename
        varchar content_type
        bigint size_bytes
        char sha256
        varchar status
        datetime created_at
    }
    NOTIFICATION_EVENTS {
        bigint id PK
        bigint notification_id FK
        bigint class_id FK
        varchar event_type
        varchar actor_type
        bigint actor_id
        bigint device_id FK
        datetime occurred_at
        datetime received_at
        varchar idempotency_key UK
    }
    NOTIFICATION_ACKNOWLEDGEMENTS {
        bigint id PK
        bigint notification_id FK
        bigint teacher_id FK
        bigint event_id FK
        datetime confirmed_at
    }
    NOTIFICATION_FORWARDS {
        bigint id PK
        bigint notification_id FK
        bigint teacher_id FK
        bigint event_id FK
        datetime forwarded_at
    }
    NOTIFICATION_REVIEWS {
        bigint id PK
        bigint notification_id FK
        varchar status
        bigint reviewer_id FK
        datetime reviewed_at
    }
    AUDIT_LOGS {
        bigint id PK
        varchar actor_type
        bigint actor_id
        varchar action
        varchar target_type
        bigint target_id
        varchar result
        datetime created_at
    }
```

## 4. 表职责与核心字段

### 4.1 组织与身份

#### schools（学校）

职责：学校级授权范围和组织根节点。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | 内部主键 |
| code | VARCHAR(64) | UK, NOT NULL | 稳定业务编码 |
| name | VARCHAR(200) | NOT NULL | 学校名称 |
| status | VARCHAR(20) | NOT NULL | active / disabled |
| created_at | DATETIME | NOT NULL | UTC |
| updated_at | DATETIME | NOT NULL | UTC |

索引：`code` 唯一；`status`。

#### grades（年级）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| school_id | BIGINT | FK schools.id, NOT NULL | 所属学校 |
| name | VARCHAR(100) | NOT NULL | 年级名称 |
| status | VARCHAR(20) | NOT NULL | active / disabled |
| created_at / updated_at | DATETIME | NOT NULL | UTC |

约束：`UNIQUE(school_id, name)`；索引 `(school_id, status)`。

#### classes（班级）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| school_id | BIGINT | FK schools.id, NOT NULL | 冗余范围字段，创建时校验 |
| grade_id | BIGINT | FK grades.id, NOT NULL | 所属年级 |
| name | VARCHAR(100) | NOT NULL | 班级名称 |
| status | VARCHAR(20) | NOT NULL | active / disabled |
| created_at / updated_at | DATETIME | NOT NULL | UTC |

约束：`UNIQUE(grade_id, name)`；索引 `(school_id, grade_id, status)`。V1 只建立一个试点班级，但结构支持未来多班级。

#### users（教师与管理员账号）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| username | VARCHAR(100) | UK, NOT NULL | 规范化后唯一；不允许模糊重复 |
| password_hash | VARCHAR(255) | NOT NULL | Argon2id 等安全哈希；绝不明文 |
| display_name | VARCHAR(100) | NOT NULL | 显示名称 |
| status | VARCHAR(20) | NOT NULL | active / disabled |
| must_change_password | BOOLEAN | NOT NULL, DEFAULT false | 管理员重置后强制修改 |
| last_login_at | DATETIME | NULL | 仅记录最近登录 |
| password_changed_at | DATETIME | NULL | |
| created_by | BIGINT | FK users.id, NULL | 管理员建号来源 |
| disabled_at | DATETIME | NULL | 停用时间 |
| created_at / updated_at | DATETIME | NOT NULL | UTC |

索引：`username` 唯一；`status`。账号停用不物理删除，保留历史关联。不得保存学生个人信息。

#### roles（角色定义）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| code | VARCHAR(50) | UK, NOT NULL | system_admin / school_admin / grade_admin / homeroom_teacher / subject_teacher |
| name | VARCHAR(100) | NOT NULL | |
| description | VARCHAR(500) | NULL | |
| is_system | BOOLEAN | NOT NULL | 系统内置角色不可随意删除 |
| created_at | DATETIME | NOT NULL | |

角色代码属于 A 类基础身份；各角色的完整权限仍受 Q09 约束。

#### permissions（权限目录）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| code | VARCHAR(100) | UK, NOT NULL | 例如 `notification.publish`、`notification.revoke.own` |
| description | VARCHAR(500) | NULL | |
| created_at | DATETIME | NOT NULL | |

权限目录属于 B 类，需在 Q09 完成后冻结。已确认的撤销范围可先使用 `notification.revoke.own`、`notification.revoke.scope` 等抽象权限。

#### user_roles（账号角色关系）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| user_id | BIGINT | FK users.id, NOT NULL | |
| role_id | BIGINT | FK roles.id, NOT NULL | |
| assigned_by | BIGINT | FK users.id, NULL | 执行分配的管理员 |
| assigned_at | DATETIME | NOT NULL | |
| revoked_at | DATETIME | NULL | 撤销时间；保留记录 |

约束：`UNIQUE(user_id, role_id)`，撤销后复用同一行并保留审计。账号可有多个角色；有效权限按所有未撤销角色计算。

#### role_permissions（角色权限映射）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| role_id | BIGINT | FK roles.id, PK | |
| permission_id | BIGINT | FK permissions.id, PK | |

复合主键 `(role_id, permission_id)`。

#### permission_scopes（授权范围）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| user_role_id | BIGINT | FK user_roles.id, NOT NULL | 范围绑定到具体角色分配 |
| scope_type | VARCHAR(20) | NOT NULL | global / school / grade / class |
| school_id | BIGINT | FK schools.id, NULL | scope_type=school/grade 时必填 |
| grade_id | BIGINT | FK grades.id, NULL | scope_type=grade 时必填 |
| class_id | BIGINT | FK classes.id, NULL | scope_type=class 时必填 |
| created_at | DATETIME | NOT NULL | |
| created_by | BIGINT | FK users.id, NULL | |

约束建议：使用数据库 CHECK 或服务层校验 `scope_type` 与范围字段一致性；`global` 不得带范围 ID。索引 `(user_role_id, scope_type)`、`(school_id)`、`(grade_id)`、`(class_id)`。具体权限管理权力仍待 Q09。

#### sessions（教师登录会话）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| user_id | BIGINT | FK users.id, NOT NULL | |
| token_hash | CHAR(64) | UK, NOT NULL | 高熵 token 的 SHA-256；不保存明文 |
| status | VARCHAR(20) | NOT NULL | active / revoked / expired |
| created_at | DATETIME | NOT NULL | |
| last_seen_at | DATETIME | NULL | |
| expires_at | DATETIME | NOT NULL | 具体时长待确认 |
| revoked_at | DATETIME | NULL | |
| ip | VARCHAR(45) | NULL | 最小化保存 |
| user_agent | VARCHAR(512) | NULL | 设备/客户端信息 |
| device_label | VARCHAR(100) | NULL | 用户可识别的设备名 |

索引：`user_id, status`；`expires_at`。多设备登录天然支持；会话注销/停用账号需立即失效。

### 4.2 设备与绑定

#### classroom_devices（教室设备）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| public_id | CHAR(36) | UK, NOT NULL | 对外设备标识（UUID） |
| class_id | BIGINT | FK classes.id, NULL, UK | 当前绑定班级；NULL 表示未绑定。唯一约束实现一班一设备 |
| status | VARCHAR(20) | NOT NULL | unbound / active / revoked |
| label | VARCHAR(100) | NULL | 设备名称 |
| hardware_info | JSON | NULL | 非敏感硬件摘要 |
| app_version | VARCHAR(50) | NULL | |
| bound_at | DATETIME | NULL | |
| bound_by | BIGINT | FK users.id, NULL | 首次绑定操作人 |
| revoked_at | DATETIME | NULL | |
| revoked_by | BIGINT | FK users.id, NULL | |
| last_seen_at | DATETIME | NULL | 最近心跳/有效通信 |
| created_at / updated_at | DATETIME | NOT NULL | |

约束：`public_id` 唯一；`class_id` 唯一（允许多个 NULL）；一个设备只有一个 `class_id`。索引 `status, last_seen_at`、`class_id`。替换设备时旧设备置 `revoked` 并清空 `class_id`，旧凭证撤销；具体历史迁移规则待 Q10。

#### device_credentials（设备凭证）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| device_id | BIGINT | FK classroom_devices.id, NOT NULL | |
| token_hash | CHAR(64) | UK, NOT NULL | 设备 token 的安全摘要 |
| credential_version | INT | NOT NULL | 轮换版本 |
| status | VARCHAR(20) | NOT NULL | active / revoked / expired |
| created_at | DATETIME | NOT NULL | |
| expires_at | DATETIME | NULL | 设备凭证有效期策略待 Q11/安全评估 |
| revoked_at | DATETIME | NULL | |
| last_used_at | DATETIME | NULL | |

索引 `(device_id, status)`。设备端 token 必须存储在 Windows 安全存储（如 DPAPI/凭据管理器）；不得写入日志或普通配置文件。

#### device_binding_events（设备绑定历史）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| device_id | BIGINT | FK classroom_devices.id, NOT NULL | |
| class_id | BIGINT | FK classes.id, NULL | 事件涉及的班级 |
| event_type | VARCHAR(30) | NOT NULL | enrolled / bound / unbound / rebound / revoked |
| actor_user_id | BIGINT | FK users.id, NULL | 操作教师/管理员 |
| occurred_at | DATETIME | NOT NULL | |
| details | JSON | NULL | 不含密钥，脱敏摘要 |

追加写入，不随设备删除。索引 `(device_id, occurred_at)`、`(class_id, occurred_at)`。

#### device_teacher_grants（教师设备授权）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| device_id | BIGINT | FK classroom_devices.id, NOT NULL | |
| class_id | BIGINT | FK classes.id, NOT NULL | |
| teacher_user_id | BIGINT | FK users.id, NOT NULL | 被授权任课教师 |
| granted_by | BIGINT | FK users.id, NOT NULL | 发起授权者（Q11 待确认具体角色） |
| granted_at | DATETIME | NOT NULL | |
| expires_at | DATETIME | NULL | 授权有效期待 Q11 |
| revoked_at | DATETIME | NULL | |
| revoked_by | BIGINT | FK users.id, NULL | |
| status | VARCHAR(20) | NOT NULL | active / revoked / expired |
| capabilities | JSON | NULL | **B/Q11**：具体能力未冻结，暂不实现 |

**Q11 待确认**：任课教师扫码后获得哪些能力、授权有效期、撤销机制、班主任更换后的处理。表结构预留，但不得据此实现最终授权规则。

#### device_pairing_codes（配对码）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| code_hash | CHAR(64) | UK, NOT NULL | 一次性短时配对码摘要 |
| purpose | VARCHAR(30) | NOT NULL | initial_bind / teacher_grant |
| class_id | BIGINT | FK classes.id, NULL | 绑定目标（B/Q11） |
| device_id | BIGINT | FK classroom_devices.id, NULL | 目标设备 |
| created_by | BIGINT | FK users.id, NULL | 生成者；设备自注册时可为空 |
| expires_at | DATETIME | NOT NULL | 有效期待 Q11；不得自行冻结具体时长 |
| used_at | DATETIME | NULL | 一次性使用 |
| used_by | BIGINT | FK users.id, NULL | 扫码教师 |
| status | VARCHAR(20) | NOT NULL | active / used / expired / revoked |

索引 `(status, expires_at)`、`(device_id)`。QR 内容不得包含长期设备密钥或教师密码。

### 4.3 通知与事件

#### notifications（通知主表）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| class_id | BIGINT | FK classes.id, NOT NULL | 所属班级 |
| school_id | BIGINT | FK schools.id, NOT NULL | 冗余范围字段，创建时校验 |
| grade_id | BIGINT | FK grades.id, NOT NULL | 冗余范围字段，创建时校验 |
| created_by | BIGINT | FK users.id, NOT NULL | 发布者 |
| title | VARCHAR(200) | NOT NULL | |
| body | TEXT | NOT NULL | 文字内容 |
| category | VARCHAR(32) | NOT NULL | 作业任务/教学通知/考试通知/临时事务/学校通知/其他 |
| priority | VARCHAR(16) | NOT NULL | normal / important / urgent |
| status | VARCHAR(32) | NOT NULL | draft / pending_review / published / delivered / confirmed / revoked / undeliverable |
| published_at | DATETIME | NULL | |
| revoked_at | DATETIME | NULL | |
| revoked_by | BIGINT | FK users.id, NULL | |
| display_duration_seconds | INT | NULL | 普通 120、重要 300、紧急 300 的展示配置；紧急结束条件仍待 Q02 |
| valid_from | DATETIME | NULL | **B/Q01**：业务有效期起点，默认值未定 |
| valid_until | DATETIME | NULL | **B/Q01**：业务有效期终点，默认值未定 |
| row_version | INT | NOT NULL, DEFAULT 0 | 技术乐观锁，不等同 Q17 业务版本 |
| created_at / updated_at | DATETIME | NOT NULL | |

索引：`(class_id, status, published_at)`、`(school_id, grade_id, status)`、`(created_by, created_at)`。`pending_review` 仅为未来审核预留，V1 不得写入；通知不得物理删除，撤销仅更新状态与时间。

#### notification_revisions（通知修改历史）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| notification_id | BIGINT | FK notifications.id, NOT NULL | |
| revision_no | INT | NOT NULL | 从 1 递增 |
| title | VARCHAR(200) | NOT NULL | 快照 |
| body | TEXT | NOT NULL | 快照 |
| category | VARCHAR(32) | NOT NULL | 快照 |
| priority | VARCHAR(16) | NOT NULL | 快照 |
| created_by | BIGINT | FK users.id, NOT NULL | 修改者 |
| created_at | DATETIME | NOT NULL | |
| change_summary | VARCHAR(500) | NULL | 脱敏说明 |

约束 `UNIQUE(notification_id, revision_no)`；索引 `(notification_id, created_at)`。修改记录属于 A 类；事件是否关联 revision 属于 C/Q17，不在本表强制冻结。

#### notification_attachments（通知附件元数据）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| notification_id | BIGINT | FK notifications.id, NOT NULL | |
| revision_id | BIGINT | FK notification_revisions.id, NULL | **C/Q17**：是否按版本归属待定 |
| storage_key | VARCHAR(500) | UK, NOT NULL | 推荐本地文件系统相对路径，不暴露给客户端；存储方案待 ADR-011 确认 |
| original_filename | VARCHAR(255) | NOT NULL | 仅用于展示；上传时净化 |
| content_type | VARCHAR(100) | NOT NULL | 服务端验证后的类型 |
| size_bytes | BIGINT | NOT NULL | ≤50 MB |
| sha256 | CHAR(64) | NOT NULL | 内容校验 |
| width / height | INT | NULL | 图片元数据 |
| status | VARCHAR(20) | NOT NULL | pending / ready / rejected / missing |
| uploaded_by | BIGINT | FK users.id, NOT NULL | |
| created_at / updated_at | DATETIME | NOT NULL | |

服务层限制：每条通知最多 9 张图片；单文件 ≤50 MB；单次上传总量 ≤100 MB；校验实际内容而非扩展名。图片格式仍待 Q06。附件二进制不入 MySQL；推荐使用服务端独立文件系统（ADR-011，待用户确认），后续可评估对象存储。已发布通知的附件随历史永久保留。

#### notification_events（送达/展示/确认/转告事件）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| notification_id | BIGINT | FK notifications.id, NOT NULL | |
| class_id | BIGINT | FK classes.id, NOT NULL | 范围查询 |
| event_type | VARCHAR(30) | NOT NULL | delivered / displayed / acknowledged / forwarded |
| actor_type | VARCHAR(20) | NOT NULL | teacher / device / system |
| actor_id | BIGINT | NULL | 用户或设备内部 ID，按类型解释 |
| device_id | BIGINT | FK classroom_devices.id, NULL | 设备来源 |
| occurred_at | DATETIME | NOT NULL | 客户端/服务端事件时间 |
| received_at | DATETIME | NOT NULL | 服务端接收时间 |
| idempotency_key | VARCHAR(100) | UK, NOT NULL | 防重复提交 |
| revision_id | BIGINT | FK notification_revisions.id, NULL | **C/Q17**：事件与版本关联待定 |
| payload | JSON | NULL | 脱敏事件数据 |

索引 `(notification_id, occurred_at)`、`(event_type, received_at)`、`(device_id, received_at)`。事件只追加；不因通知撤销删除。离线期间客户端不得伪造事件。

#### notification_acknowledgements（首次确认）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| notification_id | BIGINT | FK notifications.id, **UK**, NOT NULL | 唯一约束保证并发下只有首次确认成功 |
| teacher_id | BIGINT | FK users.id, NOT NULL | 首次确认者 |
| event_id | BIGINT | FK notification_events.id, NOT NULL | 对应事件 |
| confirmed_at | DATETIME | NOT NULL | |

索引 `(teacher_id, confirmed_at)`。确认不代表学生已阅读或知晓。只有该记录的 `teacher_id` 可以执行转告。

#### notification_forwards（转告记录）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| notification_id | BIGINT | FK notifications.id, NOT NULL | |
| teacher_id | BIGINT | FK users.id, NOT NULL | 必须等于首次确认者 |
| event_id | BIGINT | FK notification_events.id, NOT NULL | |
| forwarded_at | DATETIME | NOT NULL | |

索引 `(notification_id, forwarded_at)`。是否允许多次转告未在 PRD 明确，服务端先以事件幂等键防止重复提交，不新增唯一约束。

#### notification_reviews（审核记录，预留）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| notification_id | BIGINT | FK notifications.id, NOT NULL | |
| status | VARCHAR(20) | NOT NULL | pending / approved / rejected，未来启用时使用 |
| reviewer_id | BIGINT | FK users.id, NULL | |
| reviewed_at | DATETIME | NULL | |
| reason | VARCHAR(1000) | NULL | |
| created_at | DATETIME | NOT NULL | |

**V1 不启用审核，不写入本表**。具体字段和状态转换待 Q12 未来规则；不得据此实现审核流程。

### 4.4 同步与审计

#### sync_changes（增量同步变更日志）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK, AUTO_INCREMENT | 单调游标，客户端用 `since_id` |
| class_id | BIGINT | FK classes.id, NOT NULL | 只向所属班级设备广播 |
| entity_type | VARCHAR(40) | NOT NULL | notification / event / attachment 等 |
| entity_id | BIGINT | NOT NULL | |
| operation | VARCHAR(20) | NOT NULL | upsert / revoke / event |
| revision_id | BIGINT | NULL | **C/Q17**：是否携带版本关联待定 |
| occurred_at | DATETIME | NOT NULL | |
| created_at | DATETIME | NOT NULL | |

索引 `(class_id, id)`。使用数据库单调 ID 作为游标，避免依赖客户端时钟。V1 保留变更记录；清理策略未定，不作为业务历史删除依据。

#### sync_cursors（设备同步游标）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| device_id | BIGINT | FK classroom_devices.id, UK, NOT NULL | 每设备一行 |
| class_id | BIGINT | FK classes.id, NOT NULL | |
| cursor | BIGINT | NOT NULL | 服务端确认的最后游标，用于诊断/恢复 |
| updated_at | DATETIME | NOT NULL | |

服务端游标仅用于恢复辅助；每次同步仍由客户端携带游标，服务端返回权威增量。

#### audit_logs（审计日志）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK | |
| actor_type | VARCHAR(20) | NOT NULL | user / device / system |
| actor_id | BIGINT | NULL | 不设级联外键，避免业务删除影响审计 |
| actor_role_codes | JSON | NULL | 操作时角色快照 |
| action | VARCHAR(100) | NOT NULL | 如 notification.revoke、user.create |
| target_type | VARCHAR(50) | NOT NULL | |
| target_id | BIGINT | NULL | |
| scope_type | VARCHAR(20) | NULL | 操作时授权范围类型 |
| scope_id | BIGINT | NULL | 范围 ID |
| result | VARCHAR(20) | NOT NULL | success / denied / failed |
| ip | VARCHAR(45) | NULL | 最小化保存 |
| user_agent | VARCHAR(512) | NULL | |
| request_id | VARCHAR(100) | NULL | 请求追踪 |
| before_json | JSON | NULL | 脱敏前后快照 |
| after_json | JSON | NULL | 脱敏前后快照 |
| created_at | DATETIME | NOT NULL | |

索引 `(actor_type, actor_id, created_at)`、`(target_type, target_id, created_at)`、`(action, created_at)`。追加写入；禁止记录明文密码、token、设备密钥、完整凭证；审计日志不随业务数据删除。

## 5. 唯一约束、索引与并发要点

1. `classroom_devices.class_id` 唯一，且只允许 NULL 表示未绑定；这是“一班一设备”的数据库级基础约束。绑定/替换必须在事务中完成，并使用行锁或条件更新处理并发。
2. `notification_acknowledgements.notification_id` 唯一；确认操作使用唯一约束/插入冲突处理，保证并发下只有一个首次确认者。
3. 通知发布、撤销、修改必须在事务中写入 `notifications`、`notification_revisions`、`sync_changes`、`audit_logs`。
4. 设备凭证轮换必须撤销旧凭证；旧凭证在撤销后立即失效。凭证有效期/轮换策略待 Q11/安全评估。
5. 通知列表索引覆盖 `(class_id, status, published_at)`；同步使用 `(class_id, id)`。
6. 审计查询索引覆盖操作人、目标和时间；不得因业务删除级联删除审计。
7. 附件元数据与实际文件一致性由上传完成事务和校验任务保证；失败上传不生成可用附件。
8. 所有时间比较使用 UTC；客户端展示时转换本地时区。

## 6. 删除与历史保留策略

| 数据 | 策略 |
|---|---|
| 通知、通知修改、附件、送达/展示/确认/转告事件 | 永久保留；撤销仅改状态，不物理删除 |
| 审计日志 | 追加写入，不随业务数据删除 |
| 教师账号 | 停用而非删除；保留发布/操作关联 |
| 学校、年级、班级 | 使用状态停用；V1 不删除试点数据 |
| 会话 | 过期/撤销后可清理，但不影响审计 |
| 配对码 | 使用/过期后可清理 |
| 临时上传失败文件 | 可清理；已发布附件不清理 |
| 增量变更日志 | V1 保留；清理/压缩策略后续评估，不得影响客户端补偿同步 |
| 备份 | 按 Q08 保留周期执行，异地保存，不放入 Git |

## 7. 安全字段与敏感数据

- `users.password_hash` 使用 Argon2id 或经评估的安全密码哈希；禁止明文、可逆加密或日志输出。
- `sessions.token_hash`、`device_credentials.token_hash`、`device_pairing_codes.code_hash` 只保存高熵随机值的摘要；不保存可直接使用的明文凭证。
- 设备端凭证存储在 Windows 安全存储；不写入普通配置文件、日志或前端 localStorage。
- 附件存储路径、原始文件名和内容需校验；禁止路径穿越、可执行内容和仅依赖扩展名判断。
- 不保存学生姓名、学号、学生阅读记录等个人信息。
- 审计日志中的密码、token、设备密钥、完整请求体必须脱敏。
- IP、User-Agent 仅用于安全审计和会话识别，按最小化原则保存。

## 8. 依赖待决策问题的字段与关系

| 问题 | 当前处理 | 不得提前冻结 |
|---|---|---|
| Q01 通知有效期 | `valid_from`、`valid_until` 为 B 类候选字段；`display_duration_seconds` 仅表示展示时长 | 默认有效期、不同优先级默认值、到期后历史呈现规则 |
| Q02 紧急通知结束 | 保留 `display_duration_seconds`；紧急结束条件不在数据库强行表达 | 5 分钟与持续展示的具体关系 |
| Q04 历史保留期限 | 已确认：主展示区可移除，通知历史永久保留 | 已无未决；不得物理删除业务历史 |
| Q06 图片格式 | 附件表只存验证后的类型；格式白名单待定 | 允许格式集合 |
| Q07 图片查看器 | 已确认接收后自动打开、应用内查看器；数据库不定义客户端交互 | 自动打开的具体时机、多图切换、关闭方式 |
| Q09 权限细节 | `permissions`、`permission_scopes` 为 B 类；撤销范围已实现于权限模型 | 学校/年级管理边界、跨班级发布、角色调整规则 |
| Q10 设备更换 | `device_binding_events` 记录历史；旧设备撤销 | 历史通知迁移、旧凭证失效细节 |
| Q11 设备授权 | 班主任首次绑定已确认；`device_teacher_grants`、`device_pairing_codes` 预留，字段为 B 类 | 任课教师能力、授权有效期、撤销机制、班主任更换 |
| Q12 审核 | `notification_reviews` 预留，V1 不写入 | 审核角色、范围、状态转换、紧急免审 |
| Q16 心跳 | `last_seen_at` 为 A 类；离线阈值 60 秒已知 | 心跳间隔、容错窗口、丢失次数、重连退避 |
| Q17 修改/撤销同步 | 修改历史表为 A 类；`revision_id`、`sync_changes.revision_id`、事件关联为 C 类候选 | 是否立即同步、是否重新展示、确认/转告保留、是否新版本号、事件与版本关联 |
| Q13 认证会话 | `sessions` 表为 B 类推荐 | token 类型、TTL、续期、Cookie/CSRF 最终参数 |

## 9. 契约分类摘要

| 分类 | 数据模型内容 |
|---|---|
| A：可冻结 | 学校/年级/班级基础关系；用户基本身份；角色多对多；通知基本字段；修改历史；通知事件追加；首次确认唯一；审计追加；设备与班级一对一；会话/凭证只存摘要；同步游标机制 |
| B：候选 | 权限目录细节；角色范围管理；教师设备授权字段；配对码有效期；业务有效期字段；通知有效性展示策略；认证与会话参数；附件格式白名单；管理员管理 API |
| C：待决策 | Q16 心跳参数；Q17 通知版本、修改/撤销同步语义、事件与版本关联；Q09 剩余权限边界；Q11 授权能力与有效期；Q01 有效期默认值 |

以上 C 类内容不得直接生成为最终数据库迁移或冻结客户端契约。
