#!/usr/bin/env bash
set -euo pipefail

SERVER_IP=${SERVER_IP:?set SERVER_IP to the public IP of this server}
OPENRESTY_CONTAINER=${OPENRESTY_CONTAINER:-openresty}
CERT_DIR=${CERT_DIR:-/opt/1panel/www/ssl/class-notice-ip}
SITE=/opt/1panel/www/conf.d/00.class-notice-ip.conf
DEFAULT=/opt/1panel/apps/openresty/openresty/conf/default/00.default.conf
BACKUP_DIR=${BACKUP_DIR:-/opt/class-notice/backup}

mkdir -p "$CERT_DIR" "$BACKUP_DIR"
if [ ! -f "$CERT_DIR/fullchain.pem" ]; then
  openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes \
    -keyout "$CERT_DIR/privkey.pem" \
    -out "$CERT_DIR/fullchain.pem" \
    -subj "/CN=$SERVER_IP" \
    -addext "subjectAltName=IP:$SERVER_IP"
  chmod 600 "$CERT_DIR/privkey.pem"
  chmod 644 "$CERT_DIR/fullchain.pem"
fi

if [ -f "$DEFAULT" ]; then
  cp "$DEFAULT" "$BACKUP_DIR/00.default.conf.bak"
  mv "$DEFAULT" "$DEFAULT.disabled"
fi

cp /opt/class-notice/deploy/class-notice-ip.conf "$SITE"
docker exec "$OPENRESTY_CONTAINER" openresty -t
docker exec "$OPENRESTY_CONTAINER" openresty -s reload
echo "IP TLS enabled; this certificate is self-signed and clients must trust it or use -k."
