from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import (
    ClassroomClass,
    ClassroomDevice,
    DeviceCredential,
    User,
)


def _bootstrap_and_login(client, db) -> tuple[str, ClassroomClass]:
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    admin = db.scalar(select(User).where(User.username == "admin"))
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
    token = login.json()["access_token"]
    assigned = client.patch(
        f"/api/v1/admin/classes/{classroom.id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"homeroom_teacher_id": admin.id},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["homeroom_teacher_id"] == admin.id
    db.expire_all()
    classroom = db.get(ClassroomClass, classroom.id)
    return token, classroom


def _enroll(client) -> dict:
    response = client.post(
        "/api/v1/device-enrollments",
        json={"installation_id": "install-test-0001", "app_version": "0.1.0"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _code_from_qr(qr_payload: str) -> str:
    parsed = urlparse(qr_payload)
    return parse_qs(parsed.query)["code"][0]


def test_classes_are_filtered_by_scope(client, db):
    admin_token, classroom = _bootstrap_and_login(client, db)
    admin_classes = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert admin_classes.status_code == 200
    assert len(admin_classes.json()["items"]) == 1

    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": "scope-teacher",
            "display_name": "范围教师",
            "initial_password": "ScopePass123",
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
            "username": "scope-teacher",
            "password": "ScopePass123",
            "client_type": "desktop_teacher",
        },
    )
    teacher_token = login.json()["access_token"]
    teacher_classes = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert teacher_classes.status_code == 200
    assert [item["id"] for item in teacher_classes.json()["items"]] == [classroom.id]


def test_enrollment_bind_status_and_device_visibility(client, db):
    admin_token, classroom = _bootstrap_and_login(client, db)
    enrollment = _enroll(client)
    assert enrollment["status"] == "pending"
    code = _code_from_qr(enrollment["qr_payload"])

    status = client.get(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}",
        headers={"X-Enrollment-Secret": enrollment["enrollment_secret"]},
    )
    assert status.status_code == 200
    assert status.json()["status"] == "pending"

    bind = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": code, "class_id": classroom.id},
    )
    assert bind.status_code == 200, bind.text
    device = bind.json()
    assert device["status"] == "active"
    assert device["class_id"] == classroom.id
    assert device["is_online"] is False

    bound_status = client.get(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}",
        headers={"X-Enrollment-Secret": enrollment["enrollment_secret"]},
    )
    assert bound_status.json()["status"] == "bound"
    assert bound_status.json()["device"]["class_id"] == classroom.id

    devices = client.get(
        "/api/v1/devices", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert devices.status_code == 200
    listed = next(item for item in devices.json()["items"] if item["id"] == device["id"])
    assert listed["is_online"] is False
    one = client.get(
        f"/api/v1/devices/{device['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert one.status_code == 200

    credential = db.scalar(
        select(DeviceCredential).where(DeviceCredential.device_id == device["id"])
    )
    assert credential is not None
    assert credential.status == "active"


def test_non_homeroom_cannot_bind_and_class_is_single_device(client, db):
    admin_token, classroom = _bootstrap_and_login(client, db)
    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": "not-homeroom",
            "display_name": "非班主任",
            "initial_password": "NotHomeroom123",
            "role_assignments": [
                {
                    "role_code": "subject_teacher",
                    "scopes": [{"scope_type": "class", "class_id": classroom.id}],
                }
            ],
        },
    )
    assert created.status_code == 201
    teacher_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "not-homeroom",
            "password": "NotHomeroom123",
            "client_type": "desktop_teacher",
        },
    )
    teacher_token = teacher_login.json()["access_token"]
    enrollment = _enroll(client)
    code = _code_from_qr(enrollment["qr_payload"])
    forbidden = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json={"pairing_code": code, "class_id": classroom.id},
    )
    assert forbidden.status_code == 403

    first = _enroll(client)
    first_code = _code_from_qr(first["qr_payload"])
    bound = client.post(
        f"/api/v1/device-enrollments/{first['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": first_code, "class_id": classroom.id},
    )
    assert bound.status_code == 200

    second = _enroll(client)
    second_code = _code_from_qr(second["qr_payload"])
    conflict = client.post(
        f"/api/v1/device-enrollments/{second['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": second_code, "class_id": classroom.id},
    )
    assert conflict.status_code == 409


def test_revoke_and_repair_invalidates_old_credentials(client, db):
    admin_token, classroom = _bootstrap_and_login(client, db)
    first = _enroll(client)
    bound = client.post(
        f"/api/v1/device-enrollments/{first['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": _code_from_qr(first["qr_payload"]), "class_id": classroom.id},
    )
    device_id = bound.json()["id"]

    revoke = client.post(
        f"/api/v1/devices/{device_id}/revoke",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert revoke.status_code == 200
    assert revoke.json()["status"] == "revoked"
    db.expire_all()
    old_credentials = db.scalars(
        select(DeviceCredential).where(DeviceCredential.device_id == device_id)
    ).all()
    assert all(item.status == "revoked" for item in old_credentials)

    repair = client.post(
        f"/api/v1/devices/{device_id}/re-pair",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert repair.status_code == 200
    new_enrollment = repair.json()
    rebind = client.post(
        f"/api/v1/device-enrollments/{new_enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "pairing_code": _code_from_qr(new_enrollment["qr_payload"]),
            "class_id": classroom.id,
        },
    )
    assert rebind.status_code == 200
    assert rebind.json()["status"] == "active"
    db.expire_all()
    device = db.get(ClassroomDevice, device_id)
    assert device.status == "active"


def test_device_auth_heartbeat_and_teacher_grant(client, db):
    admin_token, classroom = _bootstrap_and_login(client, db)
    enrollment = _enroll(client)
    bound = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": _code_from_qr(enrollment["qr_payload"]), "class_id": classroom.id},
    )
    assert bound.status_code == 200
    device_id = bound.json()["id"]
    device_token = enrollment["enrollment_secret"]

    heartbeat = client.post(
        "/api/v1/device/heartbeat",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert heartbeat.status_code == 204
    wrong_heartbeat = client.post(
        "/api/v1/device/heartbeat",
        headers={"Authorization": "Bearer invalid-device-token"},
    )
    assert wrong_heartbeat.status_code == 401

    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": "grant-teacher",
            "display_name": "任课教师",
            "initial_password": "GrantPass123",
            "role_assignments": [{"role_code": "subject_teacher", "scopes": []}],
        },
    )
    assert created.status_code == 201
    teacher_id = created.json()["id"]
    teacher_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "grant-teacher",
            "password": "GrantPass123",
            "client_type": "desktop_teacher",
        },
    )
    teacher_token = teacher_login.json()["access_token"]
    before = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert before.status_code == 200
    assert before.json()["items"] == []

    grant_code = client.post(
        "/api/v1/device/teacher-grant-codes",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert grant_code.status_code == 201, grant_code.text
    grant_payload = grant_code.json()
    grant = client.post(
        f"/api/v1/device-enrollments/{grant_payload['enrollment_id']}/grant-teacher",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json={"pairing_code": _code_from_qr(grant_payload["qr_payload"])},
    )
    assert grant.status_code == 201, grant.text
    assert grant.json()["status"] == "active"
    assert grant.json()["capabilities"] == ["view", "confirm", "forward"]

    after = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert after.status_code == 200
    assert [item["id"] for item in after.json()["items"]] == [classroom.id]

    revoked = client.post(
        f"/api/v1/devices/{device_id}/teacher-grants/{teacher_id}/revoke",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    after_revoke = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert after_revoke.status_code == 200
    assert after_revoke.json()["items"] == []


def test_device_revoke_revokes_teacher_grants(client, db):
    admin_token, classroom = _bootstrap_and_login(client, db)
    enrollment = _enroll(client)
    bound = client.post(
        f"/api/v1/device-enrollments/{enrollment['enrollment_id']}/bind",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"pairing_code": _code_from_qr(enrollment["qr_payload"]), "class_id": classroom.id},
    )
    assert bound.status_code == 200, bound.text
    device_id = bound.json()["id"]
    device_token = enrollment["enrollment_secret"]

    created = client.post(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": "grant-device-revoke",
            "display_name": "授权教师",
            "initial_password": "GrantPass123",
            "role_assignments": [{"role_code": "subject_teacher", "scopes": []}],
        },
    )
    assert created.status_code == 201, created.text
    teacher_token = client.post(
        "/api/v1/auth/login",
        json={
            "username": "grant-device-revoke",
            "password": "GrantPass123",
            "client_type": "desktop_teacher",
        },
    ).json()["access_token"]

    grant_code = client.post(
        "/api/v1/device/teacher-grant-codes",
        headers={"Authorization": f"Bearer {device_token}"},
    )
    assert grant_code.status_code == 201, grant_code.text
    grant = client.post(
        f"/api/v1/device-enrollments/{grant_code.json()['enrollment_id']}/grant-teacher",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json={"pairing_code": _code_from_qr(grant_code.json()["qr_payload"])},
    )
    assert grant.status_code == 201, grant.text
    before = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert [item["id"] for item in before.json()["items"]] == [classroom.id]

    revoked = client.post(
        f"/api/v1/devices/{device_id}/revoke",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={},
    )
    assert revoked.status_code == 200, revoked.text
    after = client.get(
        "/api/v1/classes", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert after.status_code == 200
    assert after.json()["items"] == []
