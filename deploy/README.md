# Server deployment

This directory contains the Docker assets and operational scripts used to run
Class Notice on a single Linux server.

> These scripts were originally written for a specific pilot host (1Panel,
> a fixed container name and an IP endpoint). Treat paths, container names,
> domains and IPs as examples and adapt them before deploying. Never commit a
> real `.env`, database password, admin password or TLS private key.

## Contents

- `server/Dockerfile` — FastAPI image (Python 3.12, single Uvicorn worker).
- `compose.prod.yaml` — API container and one-shot migration service.
- `env.example` — deployment environment template.
- `class-notice.conf` — OpenResty/Nginx TLS site for a domain.
- `class-notice-ip.conf` — TLS site for an IP endpoint with a self-signed cert.
- `setup_ip_tls.sh` — creates a self-signed IP certificate and installs the IP site.
- `server_setup.sh` — creates the MySQL database/user, `.env` and bootstrap secret.
- `issue_cert.sh` — issues/renews a certificate through Cloudflare DNS-01.
- `install_admin_web.sh` — installs a built admin-web bundle and reloads OpenResty.
- `smoke_test.py` — checks health, login, class access and WebSocket ticket.
- `prepare_pilot.py` — assigns the bootstrap admin as the pilot class homeroom.

## Server layout

```text
/opt/class-notice/
├── compose.prod.yaml
├── .env                    # mode 600, never committed
├── server/                 # build context
├── deploy/                 # these scripts
├── acme/                   # optional acme.sh home
├── config/                 # bootstrap secret, mode 700
├── attachments/            # bind mount
└── backups/                # bind mount
```

The admin WebUI static bundle is installed outside this directory by
`install_admin_web.sh` and served by the reverse proxy at `/`.

## Initial deployment

```bash
cd /opt/class-notice
chmod 600 .env
SERVER_IP=<server-ip> bash deploy/server_setup.sh
docker compose -f compose.prod.yaml build api
docker compose -f compose.prod.yaml run --rm migrate

# Bootstrap the first administrator; the password is in config/bootstrap-admin.txt
PW=$(sed -n 's/^password=//p' config/bootstrap-admin.txt)
docker compose -f compose.prod.yaml run --rm \
  -e BOOTSTRAP_ADMIN_PASSWORD="$PW" \
  api python -m app.cli.bootstrap_admin --username admin

docker compose -f compose.prod.yaml up -d api
```

`WEB_ADMIN_SESSION_TTL_MINUTES` must be configured for WebUI administrator
login. The pilot used a temporary value of `60`; P03 is still PENDING and this
is not the final policy.

## Admin WebUI

```bash
cd admin-web
npm ci
npm run build
tar -czf /tmp/admin-web-dist.tar.gz -C dist .
# upload the archive, then on the server:
bash /opt/class-notice/deploy/install_admin_web.sh /tmp/admin-web-dist.tar.gz
```

The archive must contain `index.html` at its top level. The script replaces the
served bundle, validates it, tests and reloads OpenResty. `/api/`, `/health/`
and `/ws/` are proxied to the API.

The WebUI uses the HttpOnly `cn_session` cookie and sends `X-CSRF-Token` from
the `cn_csrf` cookie for mutations. API docs endpoints stay disabled publicly.

Browser acceptance (uses the installed Edge channel):

```bash
cd admin-web
ADMIN_PASSWORD='...' ADMIN_WEB_URL=https://<server>:<port> npm run test:e2e
```

Do not put the password in a repository or in shared shell history.

## Desktop and Android clients

Packaged clients default to the server URL configured in their build or
`.env.example`. Users can change it from the client's server settings; changing
it clears local sessions/cache as appropriate.

- `teacher-desktop` and `classroom-desktop` build NSIS installers with
  `npm run tauri build`. The installers include the public pilot certificate
  and pin its SPKI in the WebView2 arguments; the trust is scoped to the app.
- `android-teacher` uses the same endpoint by default. It trusts the public
  certificate only for that host through `network_security_config.xml`; release
  builds reject cleartext traffic.
- admin-web is a browser page and cannot auto-trust a self-signed certificate;
  install the certificate or use a trusted TLS certificate.

`CORS_ORIGINS` must include the Tauri origins
`http://tauri.localhost,https://tauri.localhost,tauri://localhost` in addition
to the browser origin.

Installers and APKs are published as GitHub Release assets, not committed to
the Git repository. Android release signing uses a keystore outside the repo;
back it up because updates must use the same key.

## TLS

Self-signed IP endpoint:

```bash
SERVER_IP=<server-ip> bash deploy/setup_ip_tls.sh
```

The script creates a certificate for the configured IP, installs the IP site
and reloads OpenResty. Clients must trust the certificate or use `curl -k`.
1Panel updates may restore the default reject site; re-run the script if that
happens.

Domain with a public CA:

```bash
DOMAIN=class.example.com ACME_EMAIL=admin@example.com bash deploy/issue_cert.sh
```

The script expects DNS-01 credentials available to acme.sh and installs the
certificate under the configured OpenResty SSL directory. Override
`OPENRESTY_CONTAINER` if your container name differs. Do not copy the Cloudflare
token into the repository.

## OpenResty

```bash
cp /opt/class-notice/deploy/class-notice-ip.conf /opt/1panel/www/conf.d/00.class-notice-ip.conf
cp /opt/class-notice/deploy/class-notice.conf /opt/1panel/www/conf.d/class-notice.conf
docker exec <openresty-container> openresty -t
docker exec <openresty-container> openresty -s reload
```

## Restart / update

```bash
cd /opt/class-notice
docker compose -f compose.prod.yaml exec -T api python -m app.cli.backup --output /backups
docker compose -f compose.prod.yaml build api
docker compose -f compose.prod.yaml run --rm migrate
docker compose -f compose.prod.yaml up -d api
curl -k -fsS https://<server>:<port>/health/ready
```

Never run `docker compose down -v` or Docker volume pruning. MySQL data is
owned by the database Compose project and must not be removed by this project.

## Backup / restore

`app.cli.backup` dumps MySQL and archives attachments into a timestamped
directory under `/backups`. `app.cli.restore` requires an explicit target
database and attachment directory; run a restore drill into a separate database
before relying on it. Offsite storage, encryption and retention are still
PENDING (Q08).

## Security checklist

- Keep `.env`, `config/`, database data and TLS private keys off Git.
- Rotate the bootstrap admin password and database password after handover.
- Do not expose MySQL or the 1Panel panel directly to the internet.
- Use a trusted certificate and a filed domain before real users.
- Restrict SSH access and remove unused keys.
