# Ubuntu + Docker 部署操作清单

> 历史参考清单（2026-12-05）。仓库后来已加入 `deploy/`、Dockerfile、Compose
> 和 OpenResty 配置；当前试点实际状态与命令以
> `docs/deployment/PILOT_DEPLOYMENT_STATUS.md` 和 `deploy/README.md` 为准。
>
> 状态：2026-12-05 基于当时仓库实现整理。
>
> 本文件是部署清单，不是已执行的生产部署记录。仓库目前没有 Dockerfile、Compose 文件或 Nginx 配置；本文中的 Docker 拓扑和参考配置为 **PROPOSED**，落地前必须先创建、审查并在测试环境验证。本文不连接任何真实服务器，不包含真实密钥。

## 0. 标签与审计结论

标签：

- **CONFIRMED**：当前仓库代码或已确认文档支持。
- **PROPOSED**：推荐方案，尚未落地或未验证。
- **PENDING**：业务参数或环境未确认。
- **BLOCKED**：当前缺少实现，不能直接执行生产部署。

审计结论：

| 项目 | 现状 |
|---|---|
| Dockerfile | **不存在** |
| Docker Compose | **不存在** |
| Nginx / 1Panel 配置 | **不存在于仓库** |
| 后端运行方式 | 当前为宿主机 Python venv + Uvicorn |
| 数据库 | MySQL 8（开发机曾用便携实例验证；生产未部署） |
| 附件 | 本地文件系统，`ATTACHMENT_STORAGE_DIR` 配置 |
| 管理 WebUI | Vue 静态前端，业务登录/管理页面尚未完成 |
| 备份恢复 | 已实现 `app.cli.backup` / `app.cli.restore` CLI，并完成本机 MySQL 演练 |
| 健康检查 | `/health/live`、`/health/ready` 已实现 |
| WebSocket | `/ws/v1`，单进程连接注册表 |
| Android | 本轮新增，不影响本次 Docker 清单 |

差异及影响：

1. 没有现成 Docker 实现，不能声称“按现有容器方案部署”。需要先实现 Dockerfile/Compose 并在测试环境验证。
2. 没有生产 Nginx 配置；1Panel 是否实际接管反向代理、证书和静态站点未知，属于 **PENDING**。
3. 管理 WebUI 业务功能未完成，不能作为本轮生产验收项。
4. 业务参数 P01/P02/P03/P04 等仍 PENDING；其中 `PAIRING_CODE_TTL_SECONDS` 未配置时设备首次配对会返回 503，是服务端有意的保护，不是部署故障。

## 1. 目标拓扑（PROPOSED）

```mermaid
flowchart TB
    Internet[公网用户 / Android / Windows 客户端]
    Panel[1Panel 管理入口\n仅管理网络/SSH 隧道]
    Edge[1Panel OpenResty/Nginx\nHTTPS :443 / HTTP :80]
    Static[管理 WebUI 静态文件\n/srv/class-notice/admin-web]
    API[api 容器\nUvicorn 单进程 :8000]
    MYSQL[(mysql 容器\nMySQL 8.4 :3306)]
    VOL[(MySQL Named Volume)]
    ATT[/srv/class-notice/attachments\n附件 Bind Mount/]
    BACKUP[/srv/class-notice/backups\n宿主机备份目录/]

    Internet -->|443 HTTPS/WSS| Edge
    Panel -.受限管理.-> Edge
    Edge -->|/api /health /ws| API
    Edge -->|/| Static
    API --> MYSQL
    MYSQL --> VOL
    API --> ATT
    API --> BACKUP
```

说明：

- 优先复用 1Panel 的 OpenResty/Nginx 作为唯一公网入口，不再启动第二套 Nginx 容器（PROPOSED）。
- 若 1Panel 无法加入 Compose 内部网络，则 API 仅绑定 `127.0.0.1:8000` 供 1Panel 反代；不得直接暴露 `0.0.0.0:8000`。
- MySQL 不映射宿主机端口，只通过 Compose 内部网络访问。
- 1Panel 管理端口不对外开放；通过 SSH 隧道、VPN 或白名单访问。
- Android 直接访问公网 API/WSS，不经过任何本机代理。

## 2. 部署前检查

- [ ] 确认目标 Ubuntu 版本与内核（`lsb_release -a`、`uname -r`）。
- [ ] 确认 2C4G、40GB 磁盘、50Mbps 对等带宽、300GB 月流量。
- [ ] 确认域名已解析到服务器，且证书方案可用（1Panel 管理或 DNS-01）。
- [ ] 确认 1Panel 安装方式、端口、管理员访问方式和备份策略。
- [ ] 确认 Docker Engine 与 Compose 插件版本。
- [ ] 确认 MySQL 容器镜像版本（建议固定 `mysql:8.4.x`，不使用 `latest`）。
- [ ] 确认附件目录、MySQL volume、备份目录的宿主机位置和磁盘余量。
- [ ] 确认 `PAIRING_CODE_TTL_SECONDS` 等 PENDING 参数是否已由开发者确认；未确认时相关功能应保持不可用，不得私自写默认值。
- [ ] 确认本次部署的 release commit/tag 与阶段验收版本。
- [ ] **BLOCKED**：Dockerfile/Compose/Nginx 参考配置尚未入仓库并测试；完成并验收前不得进入生产。

## 3. Ubuntu 环境准备

以下命令需按目标 Ubuntu 版本核对，不在本机执行。

```bash
# 系统信息
lsb_release -a
uname -r
getconf LONG_BIT

# 更新与基础工具（先确认镜像源与维护窗口）
sudo apt update
sudo apt upgrade -y
sudo apt install -y ca-certificates curl gnupg git ufw chrony

# 时间同步
sudo systemctl enable --now chrony
chronyc tracking
```

账号与 SSH：

```bash
sudo adduser deploy
sudo usermod -aG sudo deploy
# 将公钥加入 /home/deploy/.ssh/authorized_keys，权限 700/600
cat /home/deploy/.ssh/authorized_keys
sudo sshd -t
```

SSH 建议（CONFIRMED 目标，具体策略仍由运维确认）：

- 禁止 root 直接登录。
- 使用密钥认证，禁用密码登录。
- 限制来源 IP/网段。
- 修改配置前保留回滚终端会话。
- 修改后先验证新会话可登录，再关闭旧会话。

防火墙（示例，端口按实际调整）：

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
# 1Panel 端口不要直接放公网，仅允许管理 IP/VPN
sudo ufw status verbose
```

Docker Engine 安装（PROPOSED，采用 Docker 官方 Ubuntu 仓库；执行前核对 Ubuntu codename 与官方当前安装步骤）：

```bash
sudo install -m 0755 -d /etc/apt/keyrings
# 导入 Docker 官方 GPG key，添加 Docker apt source；具体命令以官方当前文档为准
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo systemctl status docker
docker version
docker compose version
docker info
docker info --format '{{.DockerRootDir}}'
```

- 将部署账号加入 `docker` 组前，理解这等同于 root 权限；若不允许，使用受控 sudo。
- 不安装第二套 Compose（如 `docker-compose` v1）造成命令混淆。
- 检查磁盘：`df -h`、`du -sh /var/lib/docker`。
- 不乱改 Docker Root Dir；若迁移，必须先停止 Docker 并完成数据迁移演练。

## 4. 项目文件与目录准备（PROPOSED 路径）

```bash
sudo mkdir -p /srv/class-notice/{admin-web,attachments,backups,config}
sudo chown -R deploy:deploy /srv/class-notice
sudo chmod 750 /srv/class-notice
sudo chmod 700 /srv/class-notice/config
```

建议：

- 仓库检出到 `/srv/class-notice/app` 或部署用户家目录，权限最小化。
- `.env` 不入库，放在 `/srv/class-notice/config/class-notice.env`，权限 `600`。
- MySQL 密码、管理密码、TLS 私钥不写入镜像、不写入 Compose YAML、不提交 Git。
- 备份目录与代码目录分离。

## 5. 环境变量清单

基于 `.env.example` 与 `server/app/core/config.py`。生产值需由开发者/运维确认。

```dotenv
APP_NAME=Class Notice API
APP_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=INFO

DATABASE_URL=mysql+pymysql://class_notice_app:<URL编码密码>@mysql:3306/class_notice?charset=utf8mb4
CORS_ORIGINS=https://<正式域名>
WS_PUBLIC_URL=wss://<正式域名>/ws/v1

ATTACHMENT_STORAGE_DIR=/data/attachments
ATTACHMENT_ALLOWED_FORMATS=JPEG,PNG,WEBP
ATTACHMENT_MAX_FILES=9
ATTACHMENT_MAX_FILE_BYTES=52428800
ATTACHMENT_MAX_TOTAL_BYTES=104857600

HEARTBEAT_INTERVAL_SECONDS=20
OFFLINE_AFTER_SECONDS=60
MISSED_HEARTBEATS_THRESHOLD=3

WS_TICKET_TTL_SECONDS=30
LOGIN_RATE_LIMIT_ATTEMPTS=5
LOGIN_RATE_LIMIT_WINDOW_SECONDS=300

# PENDING：必须在开发者确认后填写，不得使用猜测值。
# PAIRING_CODE_TTL_SECONDS=
# WEB_ADMIN_SESSION_TTL_MINUTES=
# WEB_ADMIN_IDLE_TIMEOUT_MINUTES=
# WINDOWS_SESSION_TTL_MINUTES=
# DEVICE_CREDENTIAL_TTL_MINUTES=
# MAX_NOTIFICATION_VALIDITY_HOURS=
```

要点：

- Compose 文件中的 `${MYSQL_APP_PASSWORD}` 等插值变量来自 Compose 所在目录的 `.env` 或 `--env-file`，与 API 的 `env_file` 不是同一份配置；两处密码必须一致，且都不得提交 Git。
- `DATABASE_URL` 的密码必须 URL 编码；不要把特殊字符直接拼入 URL。
- `CORS_ORIGINS` 只填管理 WebUI 正式 origin；Android 原生请求不受浏览器 CORS 限制。
- `WS_PUBLIC_URL` 必须是公网 `wss://`，否则客户端拿到的 ticket 地址不可用。
- `APP_HOST=0.0.0.0` 仅用于容器内；不要在宿主机直接以公网地址启动。
- `PAIRING_CODE_TTL_SECONDS` 未确认时，设备配对会 503；这是 **BLOCKED** 的部署前置条件，不是配置错误。
- FastAPI 的 `/docs`、`/openapi.json` 当前只在测试环境关闭，生产默认暴露；上线前应在 1Panel/Nginx 拒绝或修改应用配置（PENDING 安全策略）。

## 6. 持久化设计（PROPOSED）

| 数据 | 位置 | 生命周期 | 备份 |
|---|---|---|---|
| MySQL 数据 | Named Volume `class_notice_mysql` | 独立于容器；`down -v` 会删除 | 每日 `mysqldump` |
| 附件 | Bind Mount `/srv/class-notice/attachments` → `/data/attachments` | 宿主机真实文件 | 与数据库一起 tar.gz |
| 备份 | Bind Mount `/srv/class-notice/backups` → `/backups` | 宿主机真实文件 | 复制到异地 |
| 管理前端静态文件 | `/srv/class-notice/admin-web` | 宿主机真实文件 | 随发布包保留 |
| 配置/密钥 | `/srv/class-notice/config` | 宿主机真实文件 | 单独受控备份，不入镜像 |
| 容器日志 | Docker `json-file`，限大小/数量 | 随容器 | 不作为业务备份 |

严禁：

- 把 MySQL/附件只放在容器可写层。
- 使用 `docker compose down -v`、`docker volume rm class_notice_mysql` 清理生产数据。
- 使用 `docker system prune -a --volumes`。
- 直接复制正在运行的 MySQL 数据目录作为唯一备份。

附件目录权限：

- 容器内 API 以非 root 用户运行（参考 UID 10001）。
- 宿主机目录需允许该 UID 写入；完成后验证上传/下载。
- 不要把附件目录放在 Web 根目录或代码目录内。

## 7. 镜像与 Compose 参考草案（PROPOSED，尚未入库）

以下仅用于说明落地时需要实现的内容；**当前仓库没有这些文件**。实现后必须在测试服务器验证，再用于生产。

API Dockerfile 草案（建议路径 `docker/api.Dockerfile`，构建上下文为仓库根目录）：

```dockerfile
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# mysqldump/mysql 供 app.cli.backup/restore 使用；包名需按基础镜像核对
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-mysql-client curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server/requirements.lock server/pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.lock
COPY server/ ./
RUN pip install --no-cache-dir -e . --no-deps \
    && useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data/attachments \
    && chown -R appuser:appuser /app /data

USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/health/ready || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
```

Compose 参考草案（建议路径 `compose.prod.yaml`）：

```yaml
services:
  mysql:
    image: mysql:8.4.9
    restart: unless-stopped
    environment:
      MYSQL_DATABASE: class_notice
      MYSQL_USER: class_notice_app
      MYSQL_PASSWORD: ${MYSQL_APP_PASSWORD}
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
    command:
      - --character-set-server=utf8mb4
      - --collation-server=utf8mb4_unicode_ci
    volumes:
      - class_notice_mysql:/var/lib/mysql
    networks: [internal]
    healthcheck:
      test: ["CMD-SHELL", "mysqladmin ping -h 127.0.0.1 -u root -p$$MYSQL_ROOT_PASSWORD --silent"]
      interval: 10s
      timeout: 5s
      retries: 12
    logging:
      driver: json-file
      options: { max-size: "10m", max-file: "3" }

  migrate:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
    env_file: /srv/class-notice/config/class-notice.env
    command: ["alembic", "upgrade", "head"]
    depends_on:
      mysql:
        condition: service_healthy
    networks: [internal]
    restart: "no"

  api:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
    env_file: /srv/class-notice/config/class-notice.env
    depends_on:
      mysql:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    ports:
      - "127.0.0.1:8000:8000"   # 供 1Panel 宿主机反代；若可加入网络则删除
    volumes:
      - /srv/class-notice/attachments:/data/attachments
      - /srv/class-notice/backups:/backups
    networks: [internal]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8000/health/ready || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s
    logging:
      driver: json-file
      options: { max-size: "10m", max-file: "3" }
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true

volumes:
  class_notice_mysql:

networks:
  internal:
    driver: bridge
```

注意：

- `read_only: true` 需要确认 Python/应用不需要写入代码目录；附件和备份为挂载目录。
- `env_file` 中的密码不要通过命令行参数传入。
- `mysql:8.4.9` 需先确认目标架构和镜像来源；生产建议固定 digest。
- 若使用 1Panel 容器网络直接通信，删除 API 的 `ports`，由 1Panel 使用服务名/网络访问；两种方式必须二选一，避免冲突。
- Python 3.14 slim 若缺少依赖 wheel，应改用团队验证过的 3.12/3.13 基础镜像并重新跑测试，不得盲目上线。

## 8. 启动与迁移

在测试环境完成以下步骤，生产需按变更窗口执行：

```bash
cd /srv/class-notice/app

# 1) 检查 compose 解析与镜像
docker compose -f compose.prod.yaml config
docker compose -f compose.prod.yaml build --pull

# 2) 启动数据库
docker compose -f compose.prod.yaml up -d mysql
docker compose -f compose.prod.yaml ps
docker compose -f compose.prod.yaml logs -f mysql

# 3) 执行迁移（一次性服务）
docker compose -f compose.prod.yaml run --rm migrate

# 4) 启动 API
docker compose -f compose.prod.yaml up -d api
docker compose -f compose.prod.yaml ps
docker compose -f compose.prod.yaml logs --tail=200 api

# 5) 健康检查
curl -fsS http://127.0.0.1:8000/health/live
curl -fsS http://127.0.0.1:8000/health/ready
```

首次管理员初始化（在服务器本机、容器内执行，密码不要进入仓库/命令历史）：

```bash
docker compose -f compose.prod.yaml exec api python -m app.cli.bootstrap_admin
# 或使用受控环境变量的一次性方式；完成后立即从环境中移除
```

- 迁移必须使用 Alembic，不得手工改表。
- 迁移前备份；迁移失败不得反复盲目重跑，先阅读日志和 Alembic 版本。
- 单 Uvicorn worker；不得为“性能”随意增加 worker 导致内存/WS 注册表问题。
- API 健康不等于业务健康，必须执行 §10 的业务验证。

## 9. 1Panel / Nginx / HTTPS / WSS

现状 **PENDING**：仓库没有 Nginx 配置，也没有证据表明 1Panel 已接管域名。建议优先复用 1Panel 的 OpenResty/Nginx，不额外部署 Nginx 容器。

反向代理规则（参考，按 1Panel 实际 UI 落地）：

```nginx
client_max_body_size 110m;

location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 120s;
}

location /health/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location /ws/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
}

# 管理 WebUI 静态站点（业务完成后）
location / {
    root /srv/class-notice/admin-web;
    try_files $uri $uri/ /index.html;
}
```

要求：

- 只开放 80/443；`/api`、`/health`、`/ws` 对公网按需开放；8000/3306 不对公网。
- HTTPS 证书通过 1Panel 管理；WSS 复用同一域名证书。
- 证书私钥权限最小化；不放入仓库、镜像或备份明文。
- 强制 HTTP→HTTPS 跳转。
- WebSocket 路径必须与 `WS_PUBLIC_URL` 一致；当前契约路径为 `/ws/v1`。
- `Cursor`、`Authorization` 等请求头默认透传，不得被反向代理错误过滤。
- 上传大小限制至少覆盖 100MB 总量；同时保留应用层校验。
- 真实客户端 IP 通过 `X-Forwarded-For` 传入；应用当前按 socket/IP 记录限速，生产需验证代理下的限速键（PENDING）。
- `/docs`、`/openapi.json` 当前生产默认暴露；建议在边缘拒绝或后续代码配置关闭。
- 1Panel 管理入口不要映射到公网 80/443，不要复用业务域名。

## 10. 健康检查与业务验证

容器 `running` 不等于服务正常。

```bash
docker compose -f compose.prod.yaml ps
docker inspect --format '{{json .State.Health}}' <api-container>
curl -fsS https://<域名>/health/live
curl -fsS https://<域名>/health/ready
docker compose -f compose.prod.yaml logs --since=10m api
```

业务验收：

- [ ] 管理员登录（桌面 Bearer 或已完成的管理 WebUI）。
- [ ] 创建教师账号并分配班级范围。
- [ ] 教师登录，获取角色和范围。
- [ ] 创建草稿、上传图片、发布通知。
- [ ] 教室设备完成 enrollment、扫码绑定、接收通知并上报送达/展示。
- [ ] 教师确认、转告，状态时间线正确。
- [ ] 修改通知产生新版本；教室刷新；旧确认保留。
- [ ] 撤销通知后教室停止展示，历史保留。
- [ ] Android/教师端 WebSocket 连接成功；断线重连后 HTTP 同步补齐。
- [ ] 附件上传/下载内容一致；超过数量/大小/伪造内容被拒绝。
- [ ] 越权访问返回 403；未认证返回 401。
- [ ] 审计日志可查询，日志无明文密码/token。
- [ ] 备份文件可在隔离环境恢复并完成一致性检查。

## 11. 日志与监控

- 容器日志使用 `json-file` 限制 `max-size`/`max-file`；禁止无限增长。
- 应用日志为 stdout；不要只写容器内文件。
- 监控项（PENDING 工具与告警渠道 Q14）：
  - 磁盘使用率、inode、Docker Root Dir 空间。
  - 内存、CPU、容器重启次数。
  - `/health/ready` 失败。
  - MySQL 连接数与磁盘。
  - 附件目录增长。
  - 备份是否成功、备份文件大小/哈希。
  - 证书到期时间。
- Docker 清理：
  - 可以手动清理已确认无用的 dangling 镜像/构建缓存，但必须先评估回滚需求。
  - **禁止** `docker system prune -a --volumes`、`docker compose down -v`、删除 MySQL volume/附件目录。
  - 不要配置激进自动清理导致回滚镜像或构建缓存被删除。
- 1Panel 自身的监控/日志与业务服务分开查看。

## 12. 备份

已确认：每日备份一次，数据库和附件必须一起备份。以下参数 **PENDING（Q08）**：保留周期、异地位置、加密方式、恢复演练频率、失败通知渠道。

现有备份 CLI：

```bash
# 在 API 容器内执行；/backups 为宿主机挂载目录
docker compose -f compose.prod.yaml exec -T api \
  python -m app.cli.backup --output /backups
```

输出：

```text
/backups/class-notice-YYYYMMDD-HHMMSS/
├── database.sql        # 或 database.db（SQLite）
├── attachments.tar.gz
└── manifest.json       # 数据库/附件 SHA-256、脱敏 URL、文件数
```

一致性说明（重要）：

- `mysqldump --single-transaction` 提供数据库一致性快照。
- 当前 CLI 随后打包附件目录；数据库快照与附件打包之间不是原子操作。若期间有上传/删除，可能出现备份内附件与数据库元数据轻微不一致。
- 严格一致性方案：备份窗口短暂停止 API（`docker compose stop api`），执行备份，再启动；或在未来实现应用层只读/备份锁。
- 该取舍仍为 **PENDING**；未经确认不得声称备份是严格时间点一致的。

备份流程建议：

1. 记录当前 release commit、镜像 tag/digest。
2. 停止 API（若选择严格一致性）或进入低峰窗口。
3. 执行 `app.cli.backup`。
4. 校验 `manifest.json` 与 SHA-256。
5. 将整个备份目录复制到服务器之外（异地）。
6. 记录备份大小、耗时、结果；失败告警渠道 PENDING。
7. 恢复 API。
8. 按 Q08 确认的保留策略清理旧备份；未确认前不要自动删除。

不要：

- 只备份 MySQL volume 文件夹。
- 把备份只留在同一块磁盘或代码目录。
- 把备份提交 Git。
- 在应用仍大量写入时声称副本严格一致。

## 13. 恢复演练与全新环境恢复

目标：数据库、附件和必要配置一起恢复到另一台电脑/全新 Docker 环境。

准备：

- 新服务器目录：`/srv/class-notice/restore-attachments`、`/srv/class-notice/restore-db`。
- 新建空 MySQL 数据库（恢复脚本不会创建数据库）。
- 保留原备份目录只读副本，不在原目录上操作。

步骤：

```bash
# 1) 启动新的 MySQL（空库），创建目标数据库和账号
docker compose -f compose.prod.yaml up -d mysql
# 创建数据库/用户/授权；不得覆盖现有生产库

# 2) 恢复数据库和附件到显式目标
docker compose -f compose.prod.yaml exec -T api \
  python -m app.cli.restore \
  --backup /backups/class-notice-YYYYMMDD-HHMMSS \
  --target-database-url "mysql+pymysql://<user>:<password>@mysql:3306/class_notice_restore" \
  --attachments-dir /restore/attachments \
  --force --yes

# 3) 用恢复后的数据库和附件目录启动隔离 API 实例（不同端口/域名）
# 4) 校验
```

校验：

- `manifest.json` 哈希校验通过。
- 关键表数量、管理员账号、通知版本、事件/确认/转告、附件元数据存在。
- 附件文件 SHA-256 与元数据/原备份一致。
- `/health/ready` 正常，登录与通知读取正常。
- 恢复前后通知/历史/审计抽样一致。
- 恢复操作有记录；失败保留原数据，不反复覆盖。

注意：

- MySQL dump 恢复脚本不会 `DROP DATABASE`；目标库必须由运维明确指定。
- SQLite 目标可由 `--force` 覆盖；生产使用 MySQL，不要误用 SQLite 目标。
- 恢复完成后不要立即删除旧备份；按 Q08 保留。
- 恢复不是“把 backup 目录放进服务器”这么简单，必须验证应用可用性。

## 14. 版本更新与回滚

更新前：

1. 备份（数据库 + 附件）。
2. 记录当前镜像 tag/digest、commit、Alembic revision。
3. 阅读迁移，确认是否可回滚、是否锁表、预计时长。
4. 低峰窗口执行。

更新：

```bash
docker compose -f compose.prod.yaml build --pull api
docker compose -f compose.prod.yaml run --rm migrate
docker compose -f compose.prod.yaml up -d api
docker compose -f compose.prod.yaml ps
curl -fsS https://<域名>/health/ready
```

回滚：

- 应用：切回上一固定镜像 tag/digest，`up -d api`。
- 数据库：优先恢复备份；只有在确认 Alembic 降级安全且数据兼容时才执行 `alembic downgrade`。
- 不要使用 `down -v`。
- 回滚后重新执行健康与业务验证。

## 15. 容器安全清单

- [ ] API 容器非 root 运行（参考 UID 10001）。
- [ ] MySQL 不暴露宿主机端口。
- [ ] 1Panel/SSH 不暴露公网或仅白名单/VPN。
- [ ] 只开放 80/443（以及受控 SSH）。
- [ ] 镜像固定版本/digest，不使用 `latest`。
- [ ] `.env` 权限 600，不提交 Git，不打入镜像。
- [ ] 数据库密码、管理员密码、TLS 私钥只在受控配置文件/密钥管理中。
- [ ] 容器日志轮转。
- [ ] `no-new-privileges`、最小 capability、只读根文件系统（按应用兼容性验证）。
- [ ] 不使用 `privileged: true`。
- [ ] MySQL 用户仅授予业务库所需权限。
- [ ] 附件上传执行服务端大小/数量/内容校验。
- [ ] HTTPS/WSS 证书有效且自动续期；校验续期任务。
- [ ] `/docs` 与 `/openapi.json` 对外策略明确（建议边缘拒绝）。
- [ ] 备份文件包含敏感数据，异地存储需访问控制与加密（Q08 PENDING）。

## 16. 资源、磁盘和流量

2C4G/40GB/300GB 月流量下的建议：

- 镜像与构建缓存：预留数 GB；定期检查 `docker system df`，不要自动清理生产回滚镜像。
- 日志：单容器 `10m × 3` 仅作参考，按实际日志量调整。
- MySQL：监控数据目录；通知/审计/事件永久保留，需按增长趋势扩容。
- 附件：单文件 50MB、单次 100MB；图片下载流量计入月流量。评估 300GB 是否足够，必要时限制历史下载或提高配额。
- 备份：至少预留当前数据 2 倍以上空间；不要把唯一副本放在同一磁盘。
- 构建：在服务器构建会占用 CPU/磁盘；可在 CI/本地构建并推送镜像，服务器只拉取（PROPOSED）。
- 磁盘预警：建议 70% 告警、85% 严重，具体阈值 PENDING。
- 不得使用会误删持久化数据的激进清理。

## 17. 故障排查

| 现象 | 检查 |
|---|---|
| API 容器不断重启 | `docker compose ps`、`logs api`、环境变量/数据库连接/迁移 |
| `/health/ready` 不健康 | MySQL 是否 healthy、数据库 URL、迁移是否执行 |
| 502/504 | 1Panel 上游地址、API 端口、网络、超时 |
| WebSocket 失败 | `/ws/` Upgrade 头、WSS 证书、`WS_PUBLIC_URL`、代理超时 |
| 上传 413 | 1Panel/Nginx `client_max_body_size` 与应用限制 |
| 登录 503（管理 WebUI） | `WEB_ADMIN_SESSION_TTL_MINUTES` 未配置（P03） |
| 设备配对 503 | `PAIRING_CODE_TTL_SECONDS` 未配置（P02） |
| 附件 404/丢失 | 附件挂载路径、权限、备份恢复路径 |
| 登录限速异常 | 反向代理真实 IP、`X-Forwarded-For`、限速策略 |
| 磁盘满 | `df -h`、`docker system df`、日志/备份/附件/MySQL 增长 |
| 恢复后数据异常 | 备份哈希、目标库、附件目录、迁移版本 |

## 18. 上线验收清单

- [ ] Ubuntu 版本、磁盘、时间同步、SSH、防火墙已核对。
- [ ] Docker Engine/Compose 版本固定可用，开机启动。
- [ ] 1Panel 管理入口不暴露公网。
- [ ] 域名解析、TLS 证书、HTTP→HTTPS 正常。
- [ ] API 仅内部/受控端口可达；MySQL 无公网映射。
- [ ] 附件目录/MySQL volume/备份目录权限与持久化验证。
- [ ] Dockerfile/Compose/Nginx 参考配置已入库并经过测试（当前 **BLOCKED**）。
- [ ] 迁移成功且记录 Alembic revision。
- [ ] `/health/live`、`/health/ready` 通过。
- [ ] 管理员初始化完成且密码不落日志/仓库。
- [ ] 教师登录、发布、教室绑定/接收、确认/转告、修订/撤销主链路通过。
- [ ] Android/Windows 客户端 HTTPS/WSS 连通。
- [ ] 图片上传/下载/限制通过。
- [ ] 越权/未认证/CSRF 检查通过。
- [ ] 日志轮转、磁盘监控、健康告警可用（告警渠道 PENDING）。
- [ ] 每日备份成功、哈希校验、异地副本、隔离恢复演练通过。
- [ ] 版本更新与回滚演练完成。
- [ ] Q08/P01/P02/P03/P04 等 PENDING 项已确认或明确阻塞范围。
- [ ] 管理 WebUI 业务未完成项未标记为已上线。

## 19. PENDING / BLOCKED 汇总

**BLOCKED**

- 仓库没有 Dockerfile/Compose/Nginx 配置；必须先实现并在测试环境验证。
- 真实 1Panel 拓扑、证书和反向代理配置未审计；不得假设 1Panel 已管理现有服务。
- `PAIRING_CODE_TTL_SECONDS` 未确认时设备首次配对不可用。
- 管理 WebUI 业务登录/管理页面未完成，不能作为上线验收项。

**PENDING**

- Q08：备份保留、异地位置、加密、恢复频率、失败通知。
- P01：最大业务有效期。
- P02：配对二维码 TTL。
- P03：WebUI 管理员会话 TTL/空闲超时。
- P04：Cookie SameSite/CSRF/Origin 最终策略。
- P05：Windows/Android token 轮换细节。
- P06：管理员登录安全策略。
- Q06：图片格式白名单。
- Q14/Q15：告警、展示时段。
- 1Panel 管理入口访问方式、防火墙白名单、证书续期责任。
- 生产日志/监控/告警工具与阈值。
- 备份严格一致性窗口策略。

## 20. 参考执行顺序

1. 实现并审查 Dockerfile/Compose/Nginx 参考配置（**前置阻塞**）。
2. 测试环境构建镜像、启动 MySQL、执行迁移。
3. 测试环境跑主链路、备份、恢复。
4. 在 1Panel 配置域名/证书/反向代理，验证 HTTPS/WSS。
5. 生产预检、备份、迁移、启动、业务验收。
6. 配置每日备份、异地复制、监控和告警。
7. 完成上线验收清单后再对外提供服务。

> 本清单没有连接、修改或部署任何真实服务器。所有服务器命令均为待执行草案，执行前必须由运维按实际 Ubuntu/1Panel/Docker 版本复核。
