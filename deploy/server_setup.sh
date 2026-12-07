#!/usr/bin/env bash
set -euo pipefail

cd /opt/class-notice
mkdir -p config attachments backups
chmod 700 config
chown -R 10001:10001 attachments backups

SERVER_IP=${SERVER_IP:?set SERVER_IP to the public IP of this server}
PUBLIC_BASE_URL=${PUBLIC_BASE_URL:-https://$SERVER_IP:51443}
WS_PUBLIC_URL=${WS_PUBLIC_URL:-wss://$SERVER_IP:51443/ws/v1}
CORS_ORIGINS=${CORS_ORIGINS:-$PUBLIC_BASE_URL,http://tauri.localhost,https://tauri.localhost,tauri://localhost}
MYSQL_CONTAINER=${MYSQL_CONTAINER:-1Panel-mysql-aFoz}
MYSQL_ENV=${MYSQL_ENV:-/opt/1panel/apps/mysql/mysql/.env}
ROOT_PW=$(sed -n 's/^PANEL_DB_ROOT_PASSWORD=//p' "$MYSQL_ENV" | tr -d "'\"")
APP_PW=$(openssl rand -hex 24)

docker exec -e MYSQL_PWD="$ROOT_PW" -i "$MYSQL_CONTAINER" mysql -uroot <<SQL
CREATE DATABASE IF NOT EXISTS class_notice CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'class_notice_app'@'%' IDENTIFIED BY '${APP_PW}';
ALTER USER 'class_notice_app'@'%' IDENTIFIED BY '${APP_PW}';
GRANT ALL PRIVILEGES ON class_notice.* TO 'class_notice_app'@'%';
FLUSH PRIVILEGES;
SQL

umask 077
cat > .env <<EOF
IMAGE_TAG=pilot-20261207-1
API_BIND_IP=127.0.0.1
API_PORT=8000
EXTERNAL_NETWORK=1panel-network
ATTACHMENTS_HOST_DIR=/opt/class-notice/attachments
BACKUPS_HOST_DIR=/opt/class-notice/backups
BASE_IMAGE=docker.m.daocloud.io/library/python:3.12-slim
PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
APT_MIRROR=http://mirrors.aliyun.com
APP_NAME=Class Notice API
APP_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=INFO
DATABASE_URL=mysql+pymysql://class_notice_app:${APP_PW}@mysql:3306/class_notice?charset=utf8mb4
CORS_ORIGINS=${CORS_ORIGINS}
ATTACHMENT_STORAGE_DIR=/data/attachments
ATTACHMENT_ALLOWED_FORMATS=JPEG,PNG,WEBP
HEARTBEAT_INTERVAL_SECONDS=20
OFFLINE_AFTER_SECONDS=60
MISSED_HEARTBEATS_THRESHOLD=3
WS_TICKET_TTL_SECONDS=30
WS_PUBLIC_URL=${WS_PUBLIC_URL}
# Temporary pilot value; P02 is still PENDING.
PAIRING_CODE_TTL_SECONDS=600
EOF

if [ ! -f config/bootstrap-admin.txt ]; then
  ADMIN_PW=$(openssl rand -base64 24 | tr -d '\n')
  printf 'username=admin\npassword=%s\nnote=temporary pilot bootstrap password; change after first login\n' "$ADMIN_PW" > config/bootstrap-admin.txt
fi

chmod 600 .env config/bootstrap-admin.txt
echo "config-written"
ls -l .env config/bootstrap-admin.txt
docker exec -e MYSQL_PWD="$ROOT_PW" "$MYSQL_CONTAINER" mysql -uroot -N -e \
  "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='class_notice'; SELECT User,Host FROM mysql.user WHERE User='class_notice_app';"
