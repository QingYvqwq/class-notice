from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import base64
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass, ClassroomDevice, User
from app.services.scheduler import _sweep_offline


def _setup(client, db):
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    admin = db.scalar(select(User).where(User.username == "admin"))
    classroom = db.scalar(select(ClassroomClass))
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "AdminPass123", "client_type": "desktop_teacher"},
    )
    token = login.json()["access_token"]
    client.patch(
        f"/api/v1/admin/classes/{classroom.id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"homeroom_teacher_id": admin.id},
    )
    enrollment = client.post(
        "/api/v1/device-enrollments",
        json={"installation_id": "sync-install-1", "app_version": "0.1.0"},
    ).json()
    code = parse_qs(urlparse(enrollment["qr_payload"]).query)["code"][0]
    bound = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {token}"},
        json={"pairing_code": code, "class_id": classroom.id},
    )
    assert bound.status_code == 200
    return token, enrollment["enrollment_secret"], classroom


def _publish(client, token: str, class_id: int) -> int:
    created = client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "class_id": class_id,
            "title": "同步通知",
            "body": "同步测试",
            "category": "teaching",
            "priority": "normal",
        },
    )
    notification_id = created.json()["id"]
    published = client.post(
        f"/api/v1/notifications/{notification_id}/publish",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )
    assert published.status_code == 200
    return notification_id


def test_sync_changes_active_history_and_cursor(client, db):
    token, device_token, classroom = _setup(client, db)
    notification_id = _publish(client, token, classroom.id)

    changes = client.get(
        "/api/v1/sync/changes?since_cursor=0",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert changes.status_code == 200
    payload = changes.json()
    assert payload["changes"]
    cursor = payload["next_cursor"]
    assert any(item["entity_id"] == notification_id for item in payload["changes"])

    active = client.get(
        "/api/v1/sync/active",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert active.status_code == 200
    assert any(item["id"] == notification_id for item in active.json()["items"])

    ack = client.post(
        "/api/v1/sync/ack",
        headers={"Authorization": f"Bearer {device_token}"},
        json={"cursor": cursor},
    )
    assert ack.status_code == 204
    state = client.get(
        "/api/v1/sync/state",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert state.status_code == 200
    assert state.json()["last_sync_at"] is not None
    assert state.json()["cursor"] >= cursor

    history = client.get(
        "/api/v1/sync/history",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert history.status_code == 200


def test_teacher_websocket_ticket_and_publish_event(client, db):
    token, _device_token, classroom = _setup(client, db)
    ticket = client.post(
        "/api/v1/auth/ws-ticket",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ticket.status_code == 200
    ticket_value = ticket.json()["ticket"]

    with client.websocket_connect("/ws/v1") as websocket:
        websocket.send_json({"type": "auth", "ticket": ticket_value})
        auth = websocket.receive_json()
        assert auth["type"] == "auth.ok"
        notification_id = _publish(client, token, classroom.id)
        event = websocket.receive_json()
        assert event["type"] == "event"
        assert event["event"]["event_type"] == "notification.published"
        assert event["event"]["payload"]["notification_id"] == notification_id


def test_audit_logs_query(client, db):
    token, _device_token, classroom = _setup(client, db)
    _publish(client, token, classroom.id)
    logs = client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logs.status_code == 200
    actions = [item["action"] for item in logs.json()["items"]]
    assert "notification.publish" in actions


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2l0sAAAAASUVORK5CYII="
)


def test_sync_active_includes_attachments_and_device_download(client, db):
    token, device_token, classroom = _setup(client, db)
    notification_id = _publish(client, token, classroom.id)
    uploaded = client.post(
        "/api/v1/attachments",
        headers={"Authorization": f"Bearer {token}"},
        data={"notification_id": str(notification_id)},
        files={"file": ("photo.png", PNG, "image/png")},
    )
    assert uploaded.status_code == 201, uploaded.text
    attachment_id = uploaded.json()["id"]

    active = client.get(
        "/api/v1/sync/active",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert active.status_code == 200
    item = next(item for item in active.json()["items"] if item["id"] == notification_id)
    assert item["attachments"][0]["id"] == attachment_id

    content = client.get(
        f"/api/v1/device/attachments/{attachment_id}/content",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert content.status_code == 200
    assert content.content == PNG


def test_heartbeat_and_offline_sweep(client, db):
    token, device_token, classroom = _setup(client, db)
    heartbeat = client.post(
        "/api/v1/device/heartbeat",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert heartbeat.status_code == 204
    db.expire_all()
    device = db.scalar(select(ClassroomDevice).where(ClassroomDevice.class_id == classroom.id))
    assert device.is_online is True
    device.last_seen_at = datetime.now(timezone.utc) - timedelta(seconds=120)
    db.commit()
    offline = _sweep_offline(60)
    assert (classroom.id, device.id) in offline
    db.expire_all()
    assert db.get(ClassroomDevice, device.id).is_online is False
