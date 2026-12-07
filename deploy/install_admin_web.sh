#!/usr/bin/env bash
# Install a built admin-web bundle on the pilot server and reload OpenResty.
# Usage: install_admin_web.sh /tmp/admin-web-dist.tar.gz
# The archive must contain index.html at its top level.
set -euo pipefail

ARCHIVE=${1:?usage: install_admin_web.sh /path/to/admin-web-dist.tar.gz}
TARGET=${TARGET:-/opt/1panel/www/admin-web}
OPENRESTY_CONTAINER=${OPENRESTY_CONTAINER:-openresty}
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

if [ ! -f "$ARCHIVE" ]; then
  echo "archive not found: $ARCHIVE" >&2
  exit 1
fi

tar -xzf "$ARCHIVE" -C "$STAGE"
if [ ! -f "$STAGE/index.html" ]; then
  echo "archive is missing index.html at the top level" >&2
  exit 1
fi

install -d "$TARGET"
find "$TARGET" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
cp -a "$STAGE/." "$TARGET/"
chmod -R a+rX "$TARGET"

docker exec "$OPENRESTY_CONTAINER" openresty -t
docker exec "$OPENRESTY_CONTAINER" openresty -s reload
echo "admin-web installed to $TARGET and OpenResty reloaded"
