# Git 与 Claude Code 并行开发规范

## 1. 核心原则
任何有价值的工作都必须尽早进入 Git。不能等项目全部写完才上传。

## 2. 分支
- `main`：稳定、可部署版本。
- `develop`：集成分支（团队协作复杂时使用；单人项目也可简化）。
- `feature/backend-*`
- `feature/classroom-*`
- `feature/teacher-*`
- `docs/*`

每个 Agent 使用独立工作目录/Worktree，避免同时修改同一工作树。

## 3. 提交节奏
推荐：
- 初始化仓库后立即提交。
- 文档完成后提交。
- 每个可验收功能完成后提交。
- 每次修复完成并测试后提交。
- 不要攒到最后。

Commit 示例：
- `chore: initialize project`
- `docs: add PRD and development rules`
- `feat(server): add authentication endpoints`
- `feat(classroom): implement device pairing UI`
- `feat(teacher): add notification composer`
- `test: cover notification acknowledgement flow`

## 4. 每个阶段的固定流程
1. `git status`
2. `git branch --show-current`
3. `git pull --ff-only`（确认目标分支且工作区干净后）
4. 实现小目标
5. 运行测试/构建
6. 查看 `git diff`
7. 检查是否包含密钥/无关文件
8. `git add` 指定文件
9. `git commit`
10. `git push -u origin <branch>`
11. 把 commit hash 和 push 状态报告给用户

## 5. 禁止事项
- 不允许只在最终阶段 push。
- 不允许未经授权强推。
- 不允许将 `.env`、token、私钥、数据库备份提交。
- 不允许用 `git add .` 盲目提交，除非先检查所有变更。
- 不允许在多个 Agent 共享目录中并发编辑同一文件。
- 不允许未测试就宣称完成。

## 6. 远程推送失败
先保留本地 commit，不要反复改写历史。报告错误原因，并在网络恢复后执行普通 push。明确区分“已 commit”和“已 push”。
