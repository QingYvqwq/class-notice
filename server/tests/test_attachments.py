from __future__ import annotations

import base64

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2l0sAAAAASUVORK5CYII="
)


def _setup(client, db):
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    classroom = db.scalar(select(ClassroomClass))
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "AdminPass123", "client_type": "desktop_teacher"},
    )
    token = login.json()["access_token"]
    created = client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "class_id": classroom.id,
            "title": "附件测试",
            "body": "带图片的通知",
            "category": "teaching",
            "priority": "normal",
        },
    )
    assert created.status_code == 201
    return token, created.json()["id"]


def test_attachment_upload_metadata_and_content(client, db):
    token, notification_id = _setup(client, db)
    uploaded = client.post(
        "/api/v1/attachments",
        headers={"Authorization": f"Bearer {token}"},
        data={"notification_id": str(notification_id)},
        files={"file": ("photo.png", PNG, "image/png")},
    )
    assert uploaded.status_code == 201, uploaded.text
    body = uploaded.json()
    assert body["content_type"] == "image/png"
    assert body["notification_version"] == 1
    assert body["size_bytes"] == len(PNG)
    assert body["sha256"]

    metadata = client.get(
        f"/api/v1/attachments/{body['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert metadata.status_code == 200
    assert metadata.json()["original_filename"] == "photo.png"

    content = client.get(
        f"/api/v1/attachments/{body['id']}/content",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert content.status_code == 200
    assert content.content == PNG
    assert content.headers["content-type"].startswith("image/png")


def test_attachment_rejects_invalid_content(client, db):
    token, notification_id = _setup(client, db)
    rejected = client.post(
        "/api/v1/attachments",
        headers={"Authorization": f"Bearer {token}"},
        data={"notification_id": str(notification_id)},
        files={"file": ("not-image.txt", b"plain text", "image/png")},
    )
    assert rejected.status_code == 415
    assert rejected.json()["code"] == "UNSUPPORTED_IMAGE"


def test_attachment_count_limit(client, db):
    token, notification_id = _setup(client, db)
    for index in range(9):
        uploaded = client.post(
            "/api/v1/attachments",
            headers={"Authorization": f"Bearer {token}"},
            data={"notification_id": str(notification_id)},
            files={"file": (f"photo-{index}.png", PNG, "image/png")},
        )
        assert uploaded.status_code == 201, uploaded.text
    too_many = client.post(
        "/api/v1/attachments",
        headers={"Authorization": f"Bearer {token}"},
        data={"notification_id": str(notification_id)},
        files={"file": ("photo-10.png", PNG, "image/png")},
    )
    assert too_many.status_code == 413
    assert too_many.json()["code"] == "TOO_MANY_FILES"
