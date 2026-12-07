from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

BASE = os.environ.get("SMOKE_BASE", "https://127.0.0.1:51443")
RESOLVE = os.environ.get("SMOKE_RESOLVE", "")
PASSWORD_FILE = Path("/opt/class-notice/config/bootstrap-admin.txt")


def read_password() -> tuple[str, str]:
    username = "admin"
    password = ""
    for line in PASSWORD_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("username="):
            username = line.split("=", 1)[1]
        elif line.startswith("password="):
            password = line.split("=", 1)[1]
    if not password:
        raise SystemExit("bootstrap password not found")
    return username, password


def request(
    path: str,
    *,
    token: str | None = None,
    payload: dict | None = None,
    method: str | None = None,
):
    command = [
        "curl",
        "-k",
        "-sS",
        "-w",
        "\n%{http_code}",
        "-H",
        "Content-Type: application/json",
        f"{BASE}{path}",
    ]
    if method:
        command.extend(["-X", method])
    if RESOLVE:
        command.extend(["--resolve", RESOLVE])
    if token:
        command.extend(["-H", f"Authorization: Bearer {token}"])
    if payload is not None:
        command.extend(["--data-binary", "@-"])
    result = subprocess.run(
        command,
        input=json.dumps(payload) if payload is not None else None,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"curl failed: {result.stderr}")
    body, _, status = result.stdout.rpartition("\n")
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        parsed = None
    return int(status or 0), parsed


def main() -> int:
    username, password = read_password()
    status, login = request(
        "/api/v1/auth/login",
        payload={
            "username": username,
            "password": password,
            "client_type": "desktop_teacher",
        },
    )
    if status != 200 or not isinstance(login, dict):
        print(f"LOGIN_FAILED status={status}")
        return 1
    token = login.get("access_token")
    user = login.get("user") or {}
    print(
        "LOGIN_OK",
        f"username={user.get('username')}",
        f"must_change={user.get('must_change_password')}",
        f"token_present={bool(token)}",
    )
    status, classes = request("/api/v1/classes", token=token)
    items = (classes or {}).get("items", []) if isinstance(classes, dict) else []
    print(
        "CLASSES",
        f"status={status}",
        f"count={len(items)}",
        f"names={[item.get('name') for item in items]}",
    )
    status, notifications = request("/api/v1/notifications?limit=1", token=token)
    print("NOTIFICATIONS", f"status={status}", f"has_items={bool((notifications or {}).get('items'))}")
    status, ticket = request("/api/v1/auth/ws-ticket", token=token, method="POST")
    print("WS_TICKET", f"status={status}", f"ws_url={(ticket or {}).get('ws_url')}")
    status, ready = request("/health/ready", token=token)
    print("HEALTH", f"status={status}", f"body={ready}")
    return 0 if status == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
