# 部署与运维

> 当前 Docker、OpenResty、备份与安装脚本见 `deploy/README.md`。早期部署思路清单保留在
> `docs/development/DOCKER_UBUNTU_DEPLOYMENT_CHECKLIST.md`，仅作历史参考。

> 实施状态：服务端、管理 WebUI、Windows 教师端/教室端和 Android 教师端已实现；试点环境使用 Docker + OpenResty 部署，HTTPS/WSS、备份恢复和迁移演练已执行。生产级监控、异地备份和高可用尚未完成。

## 试点服务器
- Ubuntu
- 2 vCPU / 4 GB RAM
- 40 GB 磁盘
- 50 Mbps 对等带宽
- 300 GB 月流量

## 原则
- 本地开发与测试完成后再部署。
- 不在生产服务器直接 AI Coding。
- Nginx 对外提供 HTTPS/WSS。
- FastAPI 服务仅监听内网/本机接口，由 Nginx 反向代理。
- V1 使用单个 Uvicorn Worker；服务异常由 systemd 自动重启。
- MySQL 不对公网开放。
- 1Panel 不直接暴露公网。
- SSH 使用密钥认证，限制来源并保持系统更新。
- `.env`、密钥、证书私钥不得进入 Git。
- HTTPS/WSS 仅保护传输，不替代身份认证、会话校验和权限校验。
- 密码不得明文或可逆加密存储；使用 Argon2id 或经评估的安全密码哈希方案。
- 登录失败限速、会话安全管理、关键操作审计和必要时的二次确认属于实现要求。
- V1 暂不启用独立 MFA；CSRF 防护根据最终认证方式评估。

## 安全实现状态

| 机制 | 当前状态 |
|---|---|
| 密码哈希（Argon2id 等） | 已实现 Argon2id；未部署验证 |
| 登录失败限速 | 已实现按 IP+用户名限速 |
| 会话安全/过期 | 已实现不透明会话、撤销和停用失效；WebUI 系统管理员 TTL/空闲超时仍 PENDING（P03） |
| 服务端权限校验 | 已实现班级范围、角色和草稿访问校验 |
| 关键操作审计 | 已实现登录、通知、设备、账号等审计查询 |
| 二次确认 | 尚未实现；具体场景待确认 |
| HTTPS/WSS | 试点由 OpenResty 提供；当前为自签名 IP 证书，受信任证书待域名备案 |
| 独立 MFA | V1 暂不启用 |
| CSRF | WebUI Cookie 会话已实现 double-submit CSRF；SameSite/Origin 最终策略 PENDING（P04） |

## 必须实现
- systemd 或受控进程管理
- 日志轮转
- 健康检查
- 磁盘/内存/CPU/流量监控
- 每日数据库和附件备份
- 异地备份
- 恢复演练
- 版本回滚流程
- 数据库迁移流程

以上条目是部署与验收目标，不代表已经实现；实现状态必须在阶段报告中如实说明。

## 备份

数据库和附件必须一起备份；备份应能够迁移到另一台电脑。备份保留周期、异地目标、加密方式和恢复步骤在部署前填写（Q08 PENDING）。不能只把备份放在同一块生产磁盘，也不得放入 Git。

当前已实现：

- `python -m app.cli.backup --output <目录>`：MySQL 使用 `mysqldump --single-transaction`，SQLite 使用 sqlite3 backup API；附件打包为 tar.gz；生成 `manifest.json`，包含数据库/附件 SHA-256 和脱敏数据库 URL。
- `python -m app.cli.restore --backup <目录> --target-database-url <显式目标库> --attachments-dir <目录> --force --yes`：校验清单和文件哈希，恢复到显式目标；MySQL 目标库必须已存在，SQLite 目标可覆盖。
- 本机阶段 5 演练已验证：MySQL 8.4.9 迁移 up/down/up、数据库与 1 个附件备份、恢复到独立数据库和附件目录、通知/管理员数据与附件 SHA-256 一致。

尚未实现：自动每日调度、异地复制、加密备份、保留周期清理、生产 Nginx/systemd 和真实服务器恢复演练。Q08 未确认前不得把本机演练当作生产备份方案。
