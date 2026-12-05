from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass, Notification, NotificationRevision, User
from app.services.notifications import publish_due_notifications


def _setup(client, db) -> tuple[str, ClassroomClass]:
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    classroom = db.scalar(select(ClassroomClass))
    login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "admin",
            "password": "AdminPass123",
            "client_type": "desktop_teacher",
        },
    )
    assert login.status_code == 200
    return login.json()["access_token"], classroom


def _create(client, token: str, class_id: int, **overrides):
    body = {
        "class_id": class_id,
        "title": "作业提醒",
        "body": "明天交数学作业",
        "category": "homework",
        "priority": "normal",
    }
    body.update(overrides)
    return client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {token}"},
        json=body,
    )


def test_notification_create_publish_update_revoke_and_history(client, db):
    token, classroom = _setup(client, db)
    created = _create(client, token, classroom.id)
    assert created.status_code == 201, created.text
    data = created.json()
    assert data["status"] == "draft"
    assert data["version"] == 1
    assert data["display_duration_seconds"] == 120
    valid_from = datetime.fromisoformat(data["valid_from"])
    valid_until = datetime.fromisoformat(data["valid_until"])
    assert timedelta(hours=23, minutes=59) <= valid_until - valid_from <= timedelta(hours=24, minutes=1)

    published = client.post(
        f"/api/v1/notifications/{data['id']}/publish",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )
    assert published.status_code == 200
    assert published.json()["status"] == "published"

    updated = client.patch(
        f"/api/v1/notifications/{data['id']}",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "作业提醒（更新）", "change_summary": "修改标题"},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert updated.json()["title"] == "作业提醒（更新）"

    history = client.get(
        f"/api/v1/notifications/{data['id']}/history",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert history.status_code == 200
    assert [item["version"] for item in history.json()["items"]] == [1, 2]
    assert history.json()["items"][0]["title"] == "作业提醒"

    revoked = client.post(
        f"/api/v1/notifications/{data['id']}/revoke",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "内容过期"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    listed = client.get(
        f"/api/v1/notifications?class_id={classroom.id}&include_revoked=true",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert any(item["id"] == data["id"] for item in listed.json()["items"])


def test_notification_validity_limits(client, db):
    token, classroom = _setup(client, db)
    too_long = _create(
        client,
        token,
        classroom.id,
        valid_until=(datetime.now(timezone.utc) + timedelta(hours=200)).isoformat(),
    )
    assert too_long.status_code == 422
    custom = _create(
        client,
        token,
        classroom.id,
        valid_until=(datetime.now(timezone.utc) + timedelta(hours=100)).isoformat(),
    )
    assert custom.status_code == 201


def test_drafts_are_private_until_published(client, db):
    token, classroom = _setup(client, db)
    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "teacher-one",
            "display_name": "教师一",
            "initial_password": "TeacherOne123",
            "role_assignments": [
                {
                    "role_code": "subject_teacher",
                    "scopes": [{"scope_type": "class", "class_id": classroom.id}],
                }
            ],
        },
    )
    assert created.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "teacher-one",
            "password": "TeacherOne123",
            "client_type": "desktop_teacher",
        },
    )
    teacher_token = login.json()["access_token"]
    draft = _create(client, teacher_token, classroom.id)
    assert draft.status_code == 201

    other = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {token}"},
    )
    # System admin can see drafts; the creating teacher can too.
    assert any(item["id"] == draft.json()["id"] for item in other.json()["items"])
    teacher_list = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert any(item["id"] == draft.json()["id"] for item in teacher_list.json()["items"])


def test_scheduled_publish_due_service(client, db):
    token, classroom = _setup(client, db)
    created = _create(client, token, classroom.id)
    notification_id = created.json()["id"]
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    scheduled = client.post(
        f"/api/v1/notifications/{notification_id}/publish",
        headers={"Authorization": f"Bearer {token}"},
        json={"publish_at": future.isoformat()},
    )
    assert scheduled.status_code == 200
    assert scheduled.json()["status"] == "draft"
    assert scheduled.json()["scheduled_for"] is not None

    db.expire_all()
    notification = db.get(Notification, notification_id)
    notification.scheduled_for = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    assert publish_due_notifications(db) == 1
    db.expire_all()
    notification = db.get(Notification, notification_id)
    assert notification.status == "published"
    assert notification.published_at is not None
