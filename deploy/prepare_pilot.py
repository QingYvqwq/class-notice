from __future__ import annotations

import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8000"
PASSWORD_FILE = Path("/opt/class-notice/config/bootstrap-admin.txt")


def read_admin() -> tuple[str, str]:
    values = {}
    for line in PASSWORD_FILE.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values["username"], values["password"]


def call(path: str, *, method: str, token: str | None = None, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.status, json.loads(response.read())


username, password = read_admin()
_, login = call(
    "/api/v1/auth/login",
    method="POST",
    payload={"username": username, "password": password, "client_type": "desktop_teacher"},
)
token = login["access_token"]
user_id = login["user"]["id"]
_, classes = call("/api/v1/classes", method="GET", token=token)
class_id = classes["items"][0]["id"]
status, body = call(
    f"/api/v1/admin/classes/{class_id}",
    method="PATCH",
    token=token,
    payload={"homeroom_teacher_id": user_id},
)
print("homeroom", status, body.get("homeroom_teacher_id"), "class_id", class_id)
