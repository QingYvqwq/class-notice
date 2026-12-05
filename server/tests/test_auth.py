from __future__ import annotations

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import AuditLog, ClassroomClass, User


def _bootstrap(db, password: str = "AdminPass123") -> None:
    bootstrap_admin(db, "admin", password, "系统管理员")


def _login(client, password: str = "AdminPass123", client_type: str = "web_admin"):
    return client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": password, "client_type": client_type},
    )


def test_web_admin_login_sets_cookie_and_requires_csrf(client, db):
    _bootstrap(db)
    response = _login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] is None
    assert body["csrf_token"]
    assert "cn_session" in client.cookies
    assert "cn_csrf" in client.cookies

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == "admin"
    assert me.json()["roles"][0]["role_code"] == "system_admin"

    blocked = client.post("/api/v1/auth/logout")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "CSRF_FAILED"

    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": body["csrf_token"]},
    )
    assert logged_out.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_desktop_login_returns_bearer_token(client, db):
    _bootstrap(db)
    response = _login(client, client_type="desktop_teacher")
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert token
    assert "cn_session" not in client.cookies

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "admin"

    logout = client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}
    )
    assert logout.status_code == 204
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == 401
    )


def test_wrong_password_is_rate_limited(client, db):
    _bootstrap(db)
    for _ in range(5):
        response = _login(client, password="wrong-password")
        assert response.status_code == 401
    blocked = _login(client, password="wrong-password")
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"


def test_disabled_account_cannot_login(client, db):
    _bootstrap(db)
    user = db.scalar(select(User).where(User.username == "admin"))
    user.status = "disabled"
    db.commit()
    response = _login(client)
    assert response.status_code == 401


def _admin_token(client, db) -> str:
    _bootstrap(db)
    response = _login(client, client_type="desktop_teacher")
    assert response.status_code == 200
    return response.json()["access_token"]


def test_admin_can_create_teacher_with_class_scope(client, db):
    token = _admin_token(client, db)
    classroom = db.scalar(select(ClassroomClass))
    response = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "teacher1",
            "display_name": "张老师",
            "initial_password": "TeacherPass123",
            "role_assignments": [
                {
                    "role_code": "homeroom_teacher",
                    "scopes": [{"scope_type": "class", "class_id": classroom.id}],
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["username"] == "teacher1"
    assert body["roles"][0]["role_code"] == "homeroom_teacher"
    assert body["temporary_password"] is None

    teacher_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "teacher1",
            "password": "TeacherPass123",
            "client_type": "desktop_teacher",
        },
    )
    assert teacher_login.status_code == 200
    teacher_token = teacher_login.json()["access_token"]
    forbidden = client.get(
        "/api/v1/admin/users", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert forbidden.status_code == 403
    db.expire_all()
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "user.create"))
    assert audit is not None


def test_admin_can_revoke_all_user_sessions(client, db):
    token = _admin_token(client, db)
    classroom = db.scalar(select(ClassroomClass))
    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "teacher-sessions",
            "display_name": "王老师",
            "initial_password": "SessionPass123",
            "role_assignments": [
                {
                    "role_code": "subject_teacher",
                    "scopes": [{"scope_type": "class", "class_id": classroom.id}],
                }
            ],
        },
    )
    assert created.status_code == 201
    user_id = created.json()["id"]
    teacher_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "teacher-sessions",
            "password": "SessionPass123",
            "client_type": "desktop_teacher",
        },
    )
    teacher_token = teacher_login.json()["access_token"]
    revoke = client.post(
        f"/api/v1/admin/users/{user_id}/revoke-sessions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert revoke.status_code == 204
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {teacher_token}"}
        ).status_code
        == 401
    )


def test_admin_password_reset_revokes_old_password(client, db):
    token = _admin_token(client, db)
    classroom = db.scalar(select(ClassroomClass))
    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "teacher-reset",
            "display_name": "李老师",
            "initial_password": "OldPass123",
            "role_assignments": [
                {
                    "role_code": "subject_teacher",
                    "scopes": [{"scope_type": "class", "class_id": classroom.id}],
                }
            ],
        },
    )
    assert created.status_code == 201
    user_id = created.json()["id"]
    reset = client.post(
        f"/api/v1/admin/users/{user_id}/password-reset",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert reset.status_code == 200
    temporary_password = reset.json()["temporary_password"]
    assert temporary_password

    old_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "teacher-reset",
            "password": "OldPass123",
            "client_type": "desktop_teacher",
        },
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "teacher-reset",
            "password": temporary_password,
            "client_type": "desktop_teacher",
        },
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["must_change_password"] is True
