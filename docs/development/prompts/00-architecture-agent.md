# Claude Code 提示词：架构负责人（第一阶段，只做设计，不写业务代码）

你是本项目架构负责人。先完整阅读：
- AGENTS.md
- README.md
- docs/PRD.md
- docs/OPEN_QUESTIONS.md
- docs/ARCHITECTURE.md
- docs/API_SPEC.md
- docs/DATABASE.md
- docs/PERMISSIONS.md

目标：输出可以让服务端、教室端、教师 Windows 端并行开发的冻结设计。

本阶段不要实现业务功能，不要创建大量空文件，不要伪造完成状态。

必须交付：
1. `docs/ARCHITECTURE.md`：完善模块边界、进程结构、数据流、部署图。
2. `docs/ERD.md`：实体关系图（Mermaid）和字段字典。
3. `docs/API_SPEC.md`：REST API、请求响应、错误码、分页、认证方式。
4. `contracts/openapi.yaml`：OpenAPI 规范，供客户端生成类型/Mock。
5. `contracts/websocket-events.md`：事件 schema、重连和补偿同步规则。
6. `docs/PERMISSIONS.md`：权限矩阵，未决项标记为待产品确认。
7. `docs/DECISIONS.md`：技术决策记录（ADR）。
8. `docs/IMPLEMENTATION_PLAN.md`：按可验收小阶段拆分任务。
9. `docs/OPEN_QUESTIONS.md`：列出仍需产品负责人决定的问题。

特别要求：
- 不要自行解决 PRD 中标记待确认的业务问题。
- 对一班一设备使用数据库唯一约束/事务保证，不只靠前端检查。
- 首次确认者必须保证并发下只有一个。
- 只有首次确认者可以转告。
- WebSocket 不保证消息必达，必须设计持久化事件/同步补偿。
- 服务端是唯一权威数据源。
- 图片限制：最多 9 张、单文件 50MB、单次合计 100MB。
- 设备 60 秒无有效心跳离线；提出合理心跳间隔和网络抖动容错建议，提交产品确认。
- 设计增量同步和缓存修复，不要每次都全量下载全部历史。
- 考虑 2C4G/40GB/300GB 月流量试点资源。
- 依赖保持克制，不要为了“架构完整”引入 Redis/Celery/Microservices。
- Vue 组件库评估 shadcn-vue 与 Element Plus，给出理由。
- 所有契约字段命名、时间格式、错误格式保持一致。

Git 要求：
- 先检查 git status 和当前分支。
- 在独立分支 `docs/architecture` 工作。
- 完成后运行契约格式校验（如适用）。
- 提交一个或多个小而清晰的 commit 并 push。
- 如果 push 失败，明确报告，不得假称成功。
- 不要修改其他 Agent 的分支。
- 最后报告 commit hash、push 状态、未决事项。
