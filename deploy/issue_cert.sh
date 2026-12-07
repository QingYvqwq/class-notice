#!/usr/bin/env bash
set -euo pipefail

ACME_HOME=${ACME_HOME:-/opt/class-notice/acme}
DOMAIN=${DOMAIN:-class.example.com}
ACME_EMAIL=${ACME_EMAIL:-admin@example.com}
CERT_DIR=${CERT_DIR:-/opt/1panel/www/ssl/$DOMAIN}
OPENRESTY_CONTAINER=${OPENRESTY_CONTAINER:-openresty}

mkdir -p "$ACME_HOME" "$CERT_DIR"
if [ ! -x "$ACME_HOME/acme.sh" ]; then
  curl -fsSL --max-time 60 \
    https://raw.githubusercontent.com/acmesh-official/acme.sh/master/acme.sh \
    -o "$ACME_HOME/acme.sh"
  chmod 700 "$ACME_HOME/acme.sh"
fi
mkdir -p "$ACME_HOME/dnsapi"
if [ ! -f "$ACME_HOME/dnsapi/dns_cf.sh" ]; then
  curl -fsSL --max-time 60 \
    https://raw.githubusercontent.com/acmesh-official/acme.sh/master/dnsapi/dns_cf.sh \
    -o "$ACME_HOME/dnsapi/dns_cf.sh"
  chmod 600 "$ACME_HOME/dnsapi/dns_cf.sh"
fi

CF_TOKEN=$(python3 - <<'PY'
import json
import sqlite3

connection = sqlite3.connect('/opt/1panel/db/agent.db')
row = connection.execute(
    "select authorization from website_dns_accounts where type='CloudFlare' limit 1"
).fetchone()
print(json.loads(row[0]).get("apiKey", "") if row else "")
PY
)
if [ -z "$CF_TOKEN" ]; then
  echo "Cloudflare DNS credential not found" >&2
  exit 1
fi
export CF_Token="$CF_TOKEN"

LOG=/tmp/class-notice-acme.log
: > "$LOG"
"$ACME_HOME/acme.sh" --home "$ACME_HOME" --set-default-ca --server zerossl >>"$LOG" 2>&1
"$ACME_HOME/acme.sh" --home "$ACME_HOME" --register-account \
  -m "$ACME_EMAIL" --server zerossl >>"$LOG" 2>&1
"$ACME_HOME/acme.sh" --home "$ACME_HOME" --issue --dns dns_cf \
  -d "$DOMAIN" --server zerossl --keylength ec-256 >>"$LOG" 2>&1
"$ACME_HOME/acme.sh" --home "$ACME_HOME" --install-cert -d "$DOMAIN" \
  --key-file "$CERT_DIR/privkey.pem" \
  --fullchain-file "$CERT_DIR/fullchain.pem" \
  --reloadcmd "docker exec $OPENRESTY_CONTAINER openresty -s reload" >>"$LOG" 2>&1

chmod 600 "$CERT_DIR/privkey.pem"
chmod 644 "$CERT_DIR/fullchain.pem"
echo CERT_OK
openssl x509 -in "$CERT_DIR/fullchain.pem" -noout -subject -issuer -dates
tail -20 "$LOG"
