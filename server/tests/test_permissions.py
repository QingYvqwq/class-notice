from __future__ import annotations

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass


def _create_class(db, source: ClassroomClass, name: str) -> ClassroomClass:
    classroom = ClassroomClass(
        school_id=source.school_id,
        grade_id=source.grade_id,
        name=name,
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return classroom


def _login(client, username: str, password: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password, "client_type": "desktop_teacher"},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    assert token
    return token


def _create_user(
    client,
    admin_token: str,
    *,
    username: str,
    role_code: str,
    scopes: list[dict],
) -> tuple[int, str]:
    password = "TeacherPass123"
    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": username,
            "display_name": username,
            "initial_password": password,
            "role_assignments": [{"role_code": role_code, "scopes": scopes}],
        },
    )
    assert created.status_code == 201, created.text
    return created.json()["id"], _login(client, username, password)


def _notification(client, token: str, class_id: int, title: str) -> int:
    created = client.post(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "class_id": class_id,
            "title": title,
            "body": "权限测试",
            "category": "other",
            "priority": "normal",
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


def _setup(client, db):
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    class_a = db.scalar(select(ClassroomClass))
    class_b = _create_class(db, class_a, "第二班级")
    admin_token = _login(client, "admin", "AdminPass123")

    school_admin_id, school_admin_token = _create_user(
        client,
        admin_token,
        username="scope-school-admin",
        role_code="school_admin",
        scopes=[{"scope_type": "school", "school_id": class_a.school_id}],
    )
    grade_admin_id, grade_admin_token = _create_user(
        client,
        admin_token,
        username="scope-grade-admin",
        role_code="grade_admin",
        scopes=[
            {
                "scope_type": "grade",
                "school_id": class_a.school_id,
                "grade_id": class_a.grade_id,
            }
        ],
    )
    homeroom_a_id, homeroom_a_token = _create_user(
        client,
        admin_token,
        username="scope-homeroom-a",
        role_code="homeroom_teacher",
        scopes=[{"scope_type": "class", "class_id": class_a.id}],
    )
    subject_a_id, subject_a_token = _create_user(
        client,
        admin_token,
        username="scope-subject-a",
        role_code="subject_teacher",
        scopes=[{"scope_type": "class", "class_id": class_a.id}],
    )
    subject_b_id, subject_b_token = _create_user(
        client,
        admin_token,
        username="scope-subject-b",
        role_code="subject_teacher",
        scopes=[{"scope_type": "class", "class_id": class_b.id}],
    )
    return {
        "admin_token": admin_token,
        "school_admin": (school_admin_id, school_admin_token),
        "grade_admin": (grade_admin_id, grade_admin_token),
        "homeroom_a": (homeroom_a_id, homeroom_a_token),
        "subject_a": (subject_a_id, subject_a_token),
        "subject_b": (subject_b_id, subject_b_token),
        "class_a": class_a,
        "class_b": class_b,
    }


def test_cross_class_isolation_and_revoke_scope(client, db):
    setup = _setup(client, db)
    class_a = setup["class_a"]
    class_b = setup["class_b"]
    subject_a_id, subject_a_token = setup["subject_a"]
    subject_b_token = setup["subject_b"][1]
    homeroom_a_token = setup["homeroom_a"][1]
    school_admin_id, school_admin_token = setup["school_admin"]
    grade_admin_token = setup["grade_admin"][1]

    notification_b = _notification(client, subject_b_token, class_b.id, "B 班通知")
    auth_a = {"Authorization": f"Bearer {subject_a_token}"}

    forbidden_read = client.get(f"/api/v1/notifications/{notification_b}", headers=auth_a)
    assert forbidden_read.status_code == 403
    forbidden_status = client.get(
        f"/api/v1/notifications/{notification_b}/status", headers=auth_a
    )
    assert forbidden_status.status_code == 403
    forbidden_ack = client.post(
        f"/api/v1/notifications/{notification_b}/acknowledge",
        headers={**auth_a, "Idempotency-Key": "scope-ack-forbidden"},
    )
    assert forbidden_ack.status_code == 403
    forbidden_forward = client.post(
        f"/api/v1/notifications/{notification_b}/forward",
        headers={**auth_a, "Idempotency-Key": "scope-forward-forbidden"},
        json={},
    )
    assert forbidden_forward.status_code == 403
    forbidden_revoke = client.post(
        f"/api/v1/notifications/{notification_b}/revoke",
        headers=auth_a,
        json={},
    )
    assert forbidden_revoke.status_code == 403
    forbidden_create = client.post(
        "/api/v1/notifications",
        headers=auth_a,
        json={
            "class_id": class_b.id,
            "title": "越权创建",
            "body": "不应成功",
            "category": "other",
            "priority": "normal",
        },
    )
    assert forbidden_create.status_code == 403

    homeroom_revoke = client.post(
        f"/api/v1/notifications/{notification_b}/revoke",
        headers={"Authorization": f"Bearer {homeroom_a_token}"},
        json={},
    )
    assert homeroom_revoke.status_code == 403

    school_revoke = client.post(
        f"/api/v1/notifications/{notification_b}/revoke",
        headers={"Authorization": f"Bearer {school_admin_token}"},
        json={},
    )
    assert school_revoke.status_code == 200, school_revoke.text

    notification_b2 = _notification(client, subject_b_token, class_b.id, "B 班通知二")
    grade_revoke = client.post(
        f"/api/v1/notifications/{notification_b2}/revoke",
        headers={"Authorization": f"Bearer {grade_admin_token}"},
        json={},
    )
    assert grade_revoke.status_code == 200, grade_revoke.text

    notification_a = _notification(client, subject_a_token, class_a.id, "A 班通知")
    homeroom_other_revoke = client.post(
        f"/api/v1/notifications/{notification_a}/revoke",
        headers={"Authorization": f"Bearer {homeroom_a_token}"},
        json={},
    )
    assert homeroom_other_revoke.status_code == 403

    admin_revoke = client.post(
        f"/api/v1/notifications/{notification_a}/revoke",
        headers={"Authorization": f"Bearer {setup['admin_token']}"},
        json={},
    )
    assert admin_revoke.status_code == 200, admin_revoke.text

    own = _notification(client, subject_a_token, class_a.id, "A 班自己的通知")
    own_revoke = client.post(
        f"/api/v1/notifications/{own}/revoke",
        headers=auth_a,
        json={},
    )
    assert own_revoke.status_code == 200, own_revoke.text

    audit = client.get(
        "/api/v1/admin/audit-logs?action=notification.revoke&limit=200",
        headers={"Authorization": f"Bearer {setup['admin_token']}"},
    )
    assert audit.status_code == 200
    entries = audit.json()["items"]
    assert any(item["actor_id"] == school_admin_id for item in entries)
    assert any(item["target_id"] == notification_b for item in entries)
    assert all(item["action"] == "notification.revoke" for item in entries)

    assert subject_a_id  # scope id retained for debugging
    assert subject_a_token


def test_role_removal_and_disable_revoke_access_immediately(client, db):
    setup = _setup(client, db)
    class_a = setup["class_a"]
    subject_a_id, subject_a_token = setup["subject_a"]
    admin_token = setup["admin_token"]
    auth = {"Authorization": f"Bearer {subject_a_token}"}

    notification_a = _notification(client, subject_a_token, class_a.id, "范围通知")
    classes = client.get("/api/v1/classes", headers=auth)
    assert classes.status_code == 200
    assert [item["id"] for item in classes.json()["items"]] == [class_a.id]

    removed = client.put(
        f"/api/v1/admin/users/{subject_a_id}/roles",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"assignments": []},
    )
    assert removed.status_code == 200, removed.text
    after_removal = client.get("/api/v1/classes", headers=auth)
    assert after_removal.status_code == 200
    assert after_removal.json()["items"] == []
    blocked = client.get(f"/api/v1/notifications/{notification_a}", headers=auth)
    assert blocked.status_code == 403

    restored = client.put(
        f"/api/v1/admin/users/{subject_a_id}/roles",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "assignments": [
                {
                    "role_code": "subject_teacher",
                    "scopes": [{"scope_type": "class", "class_id": class_a.id}],
                }
            ]
        },
    )
    assert restored.status_code == 200, restored.text
    assert client.get("/api/v1/classes", headers=auth).json()["items"]

    disabled = client.patch(
        f"/api/v1/admin/users/{subject_a_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200, disabled.text
    after_disable = client.get("/api/v1/auth/me", headers=auth)
    assert after_disable.status_code == 401
