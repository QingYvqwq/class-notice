from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass, ClassroomDevice, Notification, NotificationAcknowledgement, User


def _setup(client, db):
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    admin = db.scalar(select(User).where(User.username == "admin"))
    classroom = db.scalar(select(ClassroomClass))
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "AdminPass123", "client_type": "desktop_teacher"},
    )
    admin_token = login.json()["access_token"]
    assigned = client.patch(
        f"/api/v1/admin/classes/{classroom.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"homeroom_teacher_id": admin.id},
    )
    assert assigned.status_code == 200
    enrollment = client.post(
        "/api/v1/device-enrollments",
        json={"installation_id": "event-install-1", "app_version": "0.1.0"},
    ).json()
    code = parse_qs(urlparse(enrollment["qr_payload"]).query)["code"][0]
    bound = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": code, "class_id": classroom.id},
    )
    assert bound.status_code == 200
    device_token = enrollment["enrollment_secret"]

    def create_teacher(name: str, password: str) -> tuple[int, str]:
        created = client.post(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "username": name,
                "display_name": name,
                "initial_password": password,
                "role_assignments": [
                    {
                        "role_code": "subject_teacher",
                        "scopes": [{"scope_type": "class", "class_id": classroom.id}],
                    }
                ],
            },
        )
        assert created.status_code == 201, created.text
        login = client.post(
            "/api/v1/auth/login",
            json={"username": name, "password": password, "client_type": "desktop_teacher"},
        )
        return created.json()["id"], login.json()["access_token"]

    teacher1_id, teacher1_token = create_teacher("event-teacher-1", "TeacherPass1")
    teacher2_id, teacher2_token = create_teacher("event-teacher-2", "TeacherPass2")
    return admin_token, device_token, (teacher1_id, teacher1_token), (teacher2_id, teacher2_token), classroom


def _notification(client, admin_token: str, class_id: int) -> int:
    created = client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "class_id": class_id,
            "title": "事件测试通知",
            "body": "请确认",
            "category": "teaching",
            "priority": "important",
        },
    )
    assert created.status_code == 201, created.text
    notification_id = created.json()["id"]
    published = client.post(
        f"/api/v1/notifications/{notification_id}/publish",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={},
    )
    assert published.status_code == 200
    return notification_id


def test_device_event_acknowledge_forward_and_version_isolation(client, db):
    admin_token, device_token, (teacher1_id, teacher1_token), (teacher2_id, teacher2_token), classroom = _setup(client, db)
    notification_id = _notification(client, admin_token, classroom.id)

    delivered = client.post(
        f"/api/v1/notifications/{notification_id}/events",
        headers={
            "Authorization": f"Bearer {device_token}",
            "Idempotency-Key": "delivered-event-1",
        },
        json={
            "event_type": "delivered",
            "notification_version": 1,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert delivered.status_code == 202, delivered.text
    db.expire_all()
    assert db.get(Notification, notification_id).status == "delivered"

    ack = client.post(
        f"/api/v1/notifications/{notification_id}/acknowledge",
        headers={
            "Authorization": f"Bearer {teacher1_token}",
            "Idempotency-Key": "ack-key-1",
        },
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["notification_version"] == 1
    assert ack.json()["teacher_id"] == teacher1_id

    duplicate_ack = client.post(
        f"/api/v1/notifications/{notification_id}/acknowledge",
        headers={
            "Authorization": f"Bearer {teacher1_token}",
            "Idempotency-Key": "ack-key-1",
        },
    )
    assert duplicate_ack.status_code == 200

    other_ack = client.post(
        f"/api/v1/notifications/{notification_id}/acknowledge",
        headers={
            "Authorization": f"Bearer {teacher2_token}",
            "Idempotency-Key": "ack-key-2",
        },
    )
    assert other_ack.status_code == 409

    forward = client.post(
        f"/api/v1/notifications/{notification_id}/forward",
        headers={
            "Authorization": f"Bearer {teacher1_token}",
            "Idempotency-Key": "forward-key-1",
        },
        json={"note": "已转告"},
    )
    assert forward.status_code == 200, forward.text
    assert forward.json()["teacher_id"] == teacher1_id
    forbidden_forward = client.post(
        f"/api/v1/notifications/{notification_id}/forward",
        headers={
            "Authorization": f"Bearer {teacher2_token}",
            "Idempotency-Key": "forward-key-2",
        },
    )
    assert forbidden_forward.status_code == 403

    updated = client.patch(
        f"/api/v1/notifications/{notification_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"title": "事件测试通知（新版本）", "change_summary": "修改"},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert updated.json()["status"] == "published"
    db.expire_all()
    old_ack = db.scalar(
        select(NotificationAcknowledgement).where(
            NotificationAcknowledgement.notification_id == notification_id,
            NotificationAcknowledgement.notification_version == 1,
        )
    )
    assert old_ack is not None

    new_ack = client.post(
        f"/api/v1/notifications/{notification_id}/acknowledge",
        headers={
            "Authorization": f"Bearer {teacher2_token}",
            "Idempotency-Key": "ack-key-3",
        },
    )
    assert new_ack.status_code == 200, new_ack.text
    assert new_ack.json()["notification_version"] == 2
    assert new_ack.json()["teacher_id"] == teacher2_id

    old_forward = client.post(
        f"/api/v1/notifications/{notification_id}/forward",
        headers={
            "Authorization": f"Bearer {teacher1_token}",
            "Idempotency-Key": "forward-key-3",
        },
    )
    assert old_forward.status_code == 403
