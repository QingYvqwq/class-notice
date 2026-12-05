from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass, User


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
        json={"installation_id": "status-install-1", "app_version": "0.1.0"},
    ).json()
    code = parse_qs(urlparse(enrollment["qr_payload"]).query)["code"][0]
    bound = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": code, "class_id": classroom.id},
    )
    assert bound.status_code == 200
    device_token = enrollment["enrollment_secret"]

    def create_teacher(name: str, password: str, scopes: list[dict]) -> tuple[int, str]:
        created = client.post(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "username": name,
                "display_name": name,
                "initial_password": password,
                "role_assignments": [{"role_code": "subject_teacher", "scopes": scopes}],
            },
        )
        assert created.status_code == 201, created.text
        login = client.post(
            "/api/v1/auth/login",
            json={"username": name, "password": password, "client_type": "desktop_teacher"},
        )
        assert login.status_code == 200, login.text
        return created.json()["id"], login.json()["access_token"]

    teacher1_id, teacher1_token = create_teacher(
        "status-teacher-1",
        "TeacherPass1",
        [{"scope_type": "class", "class_id": classroom.id}],
    )
    teacher2_id, teacher2_token = create_teacher(
        "status-teacher-2",
        "TeacherPass2",
        [{"scope_type": "class", "class_id": classroom.id}],
    )
    outsider_id, outsider_token = create_teacher("status-outsider", "TeacherPass3", [])
    return {
        "admin_token": admin_token,
        "device_token": device_token,
        "classroom": classroom,
        "teacher1": (teacher1_id, teacher1_token),
        "teacher2": (teacher2_id, teacher2_token),
        "outsider": (outsider_id, outsider_token),
    }


def _create_notification(client, token: str, class_id: int) -> int:
    created = client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "class_id": class_id,
            "title": "状态测试通知",
            "body": "请确认",
            "category": "teaching",
            "priority": "important",
        },
    )
    assert created.status_code == 201, created.text
    notification_id = created.json()["id"]
    published = client.post(
        f"/api/v1/notifications/{notification_id}/publish",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )
    assert published.status_code == 200, published.text
    return notification_id


def _device_event(client, device_token: str, notification_id: int, event_type: str, key: str):
    response = client.post(
        f"/api/v1/notifications/{notification_id}/events",
        headers={
            "Authorization": f"Bearer {device_token}",
            "Idempotency-Key": key,
        },
        json={
            "event_type": event_type,
            "notification_version": 1,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert response.status_code == 202, response.text


def test_notification_status_summary_and_timeline(client, db):
    setup = _setup(client, db)
    admin_token = setup["admin_token"]
    device_token = setup["device_token"]
    classroom = setup["classroom"]
    teacher1_id, teacher1_token = setup["teacher1"]
    teacher2_id, teacher2_token = setup["teacher2"]

    notification_id = _create_notification(client, admin_token, classroom.id)
    _device_event(client, device_token, notification_id, "delivered", "status-delivered-1")
    _device_event(client, device_token, notification_id, "displayed", "status-displayed-1")

    ack1 = client.post(
        f"/api/v1/notifications/{notification_id}/acknowledge",
        headers={
            "Authorization": f"Bearer {teacher1_token}",
            "Idempotency-Key": "status-ack-1",
        },
    )
    assert ack1.status_code == 200, ack1.text
    forward1 = client.post(
        f"/api/v1/notifications/{notification_id}/forward",
        headers={
            "Authorization": f"Bearer {teacher1_token}",
            "Idempotency-Key": "status-forward-1",
        },
        json={"note": "已转告"},
    )
    assert forward1.status_code == 200, forward1.text

    updated = client.patch(
        f"/api/v1/notifications/{notification_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"title": "状态测试通知（新版本）", "change_summary": "修改"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["version"] == 2
    client.post(
        f"/api/v1/notifications/{notification_id}/events",
        headers={
            "Authorization": f"Bearer {device_token}",
            "Idempotency-Key": "status-delivered-2",
        },
        json={
            "event_type": "delivered",
            "notification_version": 2,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    ack2 = client.post(
        f"/api/v1/notifications/{notification_id}/acknowledge",
        headers={
            "Authorization": f"Bearer {teacher2_token}",
            "Idempotency-Key": "status-ack-2",
        },
    )
    assert ack2.status_code == 200, ack2.text

    response = client.get(
        f"/api/v1/notifications/{notification_id}/status",
        headers={"Authorization": f"Bearer {teacher1_token}"},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["notification_id"] == notification_id
    assert data["current_version"] == 2
    assert [item["version"] for item in data["versions"]] == [1, 2]

    version1, version2 = data["versions"]
    assert version1["delivered_count"] == 1
    assert version1["displayed_count"] == 1
    assert version1["first_delivered_at"].endswith("+00:00")
    assert version1["acknowledged_by"] == teacher1_id
    assert version1["acknowledged_by_name"] == "status-teacher-1"
    assert version1["forwarded_count"] == 1
    assert version1["forwarded_by"] == teacher1_id
    assert version1["last_forwarded_at"] is not None

    assert version2["delivered_count"] == 1
    assert version2["displayed_count"] == 0
    assert version2["acknowledged_by"] == teacher2_id
    assert version2["forwarded_count"] == 0

    kinds = [item["kind"] for item in data["timeline"]]
    assert kinds == [
        "delivered",
        "displayed",
        "acknowledged",
        "forwarded",
        "delivered",
        "acknowledged",
    ]
    delivered_event = data["timeline"][0]
    assert delivered_event["notification_version"] == 1
    assert delivered_event["device_id"] is not None
    assert delivered_event["device_name"]
    acknowledged_event = data["timeline"][2]
    assert acknowledged_event["actor_id"] == teacher1_id
    assert acknowledged_event["actor_name"] == "status-teacher-1"


def test_notification_status_rejects_outside_scope_and_other_draft(client, db):
    setup = _setup(client, db)
    admin_token = setup["admin_token"]
    teacher1_token = setup["teacher1"][1]
    outsider_token = setup["outsider"][1]
    classroom = setup["classroom"]

    notification_id = _create_notification(client, admin_token, classroom.id)
    forbidden = client.get(
        f"/api/v1/notifications/{notification_id}/status",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert forbidden.status_code == 403

    draft = client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "class_id": classroom.id,
            "title": "未发布草稿",
            "body": "草稿内容",
            "category": "other",
            "priority": "normal",
        },
    )
    assert draft.status_code == 201
    draft_id = draft.json()["id"]
    draft_forbidden = client.get(
        f"/api/v1/notifications/{draft_id}/status",
        headers={"Authorization": f"Bearer {teacher1_token}"},
    )
    assert draft_forbidden.status_code == 403
    draft_owner = client.get(
        f"/api/v1/notifications/{draft_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert draft_owner.status_code == 200
    assert draft_owner.json()["versions"][0]["delivered_count"] == 0
    assert draft_owner.json()["timeline"] == []
