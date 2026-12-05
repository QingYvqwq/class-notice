# 班级信息传递平台（Class Notice）

这是 V1 单班级试点的项目启动包。当前开发范围：Python 服务端、Windows 教师端、Windows 教室端。Android APP 暂缓。

## 开始前
1. 阅读 `docs/PRD.md`。
2. 阅读 `docs/OPEN_QUESTIONS.md`，不要让 Agent 自行猜测未决业务规则。
3. 阅读 `AGENTS.md`。所有 Claude Code 窗口都必须遵守。
4. 先完成架构设计和接口契约，再并行开发。
5. 生产服务器暂时不要作为开发环境。

## 目录
- `server/`：后端（由开发阶段创建）
- `teacher-desktop/`：Windows 教师端
- `classroom-desktop/`：Windows 教室端
- `admin-web/`：管理 WebUI（建议核心链路稳定后实现）
- `docs/`：需求、架构、权限、测试、部署规范
- `contracts/`：API、事件、数据契约
- `prompts/`：分阶段 Claude Code 提示词
- `scripts/`：工程辅助脚本

## 重要约定
- 不允许把密钥、`.env`、证书、生产数据库备份提交到 Git。
- 不允许直接在生产服务器上开发。
- 每个阶段完成后必须测试、提交 Git、推送远程仓库。
- 没有通过验收的阶段，不得标记完成。
- 不允许 Agent 擅自修改已冻结的接口和业务规则。
