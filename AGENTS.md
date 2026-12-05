# 全局开发约束（所有 Agent 必须遵守）

## 1. 工作方式
- 开始工作前先阅读 `README.md`、`docs/PRD.md`、`docs/OPEN_QUESTIONS.md` 和本文件。
- 先检查 `git status`、当前分支、最近提交；不得覆盖或丢弃用户已有修改。
- 只处理当前分配的模块和任务。不得擅自修改其他模块。
- 开始前先给出：理解的目标、计划修改的文件、依赖的接口、验收方式。
- 完成后必须运行相关测试、格式检查、构建检查，并汇报真实结果。
- 不得声称执行过未实际执行的命令或测试。
- 不得把“代码已生成”说成“功能已完成”。

## 2. Git 强制规则
- 所有工作必须在 Git 管理下进行。
- 每个独立阶段结束时必须创建有意义的 commit。
- 通过测试后立即 commit，并 push 到远程仓库。
- 未经用户明确同意，不得直接向 `main` 推送；使用功能分支和 Pull Request（或由用户审核后合并）。
- 不得使用 `git reset --hard`、`git clean -fd`、强制推送、覆盖式 checkout 等破坏性命令，除非用户明确授权。
- 不得把多个不相关阶段堆积到一个提交。
- 不得只在最后一次性上传全部代码。
- 如果当前环境无法访问远程仓库，必须明确说明“本地已提交、远程未推送”，并给出具体原因和命令；不能假称已上传。
- 每次任务结束都要提供：分支名、修改文件、测试结果、commit hash、push 状态、未解决问题。

## 3. Git 提交节奏
每个可独立验收的小阶段完成后提交，例如：
- `chore: initialize repository structure`
- `docs: add product requirements and architecture`
- `feat(server): implement authentication foundation`
- `feat(classroom): add device pairing flow`
- `feat(teacher): implement notification composer`
- `test: add notification lifecycle integration tests`
- `fix(classroom): recover websocket after network loss`

推荐每个 Agent 使用独立分支或 Git Worktree。禁止多个 Agent 同时在同一工作目录修改同一文件。

## 4. 架构与接口
- 以 `docs/PRD.md` 为业务需求基准。
- 未决事项以 `docs/OPEN_QUESTIONS.md` 为准；不得自行编造默认值。
- `contracts/` 中冻结的契约是客户端与服务端共同依据。
- 修改 API、事件、数据库公共字段前，必须先提出变更说明并更新契约，获得用户/架构负责人确认后再实现。
- 客户端不得直接连接 MySQL。
- 客户端不得自行决定服务端权威状态。
- 业务权限必须由服务端验证，不能只依赖前端隐藏按钮。

## 5. 技术方向
- 后端：Python + FastAPI + SQLAlchemy 2 + Alembic + Pydantic + MySQL。
- Windows 客户端：Tauri 2 + Vue 3 + TypeScript。
- 教室端本地缓存：SQLite。
- 管理 WebUI：Vue 3 + TypeScript + Vite + Vue Router + Pinia + Tailwind CSS + shadcn-vue（架构阶段已确认）。
- Android 客户端：Kotlin + Jetpack Compose（后续阶段，不在 V1 实现）。
- 采用模块化单体，不在 V1 引入微服务。
- 除非有明确证据，不引入 Redis、Celery、Kubernetes 等额外基础设施。

## 6. 安全
- 禁止提交 API Key、密码、token、私钥、证书私钥、生产 `.env`。
- 所有输入必须服务端校验。
- 上传文件必须验证大小、类型及文件实际内容；不能只信任扩展名或 MIME。
- 管理员密码使用 Argon2id 或经评估的安全密码哈希方案；禁止明文或可逆加密存储。
- 登录限速、会话安全、权限检查、审计日志必须落实。
- 1Panel、MySQL 不得直接暴露公网。
- 不得在日志中记录明文密码、完整 token 或敏感凭证。

## 7. 代码质量
- 类型清晰，模块职责单一。
- 关键业务规则必须有自动化测试。
- 数据库变更必须使用 Alembic migration。
- API 文档以 OpenAPI 为基础维护。
- 不允许用大量 TODO、假数据或空函数冒充已实现功能。
- 不允许为了通过测试而删除或弱化测试。
- 依赖必须有明确版本约束和锁定策略。

## 8. UI/UX
- 避免通用 AI 仪表盘模板感。
- 不滥用渐变、玻璃拟态、发光边框、卡片和动效。
- 视觉语言统一，但教师端与教室端交互必须符合各自场景。
- 状态不能只靠颜色表达，必须有文字或图标辅助。
- 页面必须接入真实状态和错误反馈；不能只交付静态稿。
- 必须实际运行并检查窗口尺寸、缩放、空状态、加载态、错误态。

## 9. 阶段交付格式
每次结束必须输出：
1. 本阶段完成内容。
2. 修改/新增文件。
3. 执行的测试和实际结果。
4. 未完成事项与风险。
5. Git 分支。
6. Commit hash。
7. 是否已 push；若未 push，原因是什么。
8. 下一步建议。

除非用户明确要求，不得自行进入下一阶段。
