from __future__ import annotations

from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_admin
from app.models import ClassroomClass, Grade, School


def _login(client, username: str, password: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password, "client_type": "desktop_teacher"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _admin_token(client, db) -> str:
    bootstrap_admin(db, "admin", "AdminPass123", "系统管理员")
    return _login(client, "admin", "AdminPass123")


def test_organization_and_class_creation(client, db):
    token = _admin_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    organization = client.get("/api/v1/admin/classes/organization", headers=headers)
    assert organization.status_code == 200, organization.text
    schools = organization.json()["schools"]
    assert schools and schools[0]["grades"]
    school_id = schools[0]["id"]
    grade_id = schools[0]["grades"][0]["id"]

    created = client.post(
        "/api/v1/admin/classes",
        headers=headers,
        json={"name": "高一(2)班", "school_id": school_id, "grade_id": grade_id},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "高一(2)班"
    assert body["homeroom_teacher_id"] is None
    assert body["school_id"] == school_id
    assert body["grade_id"] == grade_id
    assert db.get(ClassroomClass, body["id"]) is not None

    duplicate = client.post(
        "/api/v1/admin/classes",
        headers=headers,
        json={"name": "高一(2)班", "school_id": school_id, "grade_id": grade_id},
    )
    assert duplicate.status_code == 409


def test_class_creation_homeroom_access_and_permissions(client, db):
    token = _admin_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}
    organization = client.get("/api/v1/admin/classes/organization", headers=headers).json()
    school_id = organization["schools"][0]["id"]
    grade_id = organization["schools"][0]["grades"][0]["id"]

    teacher = client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "username": "homeroom2",
            "display_name": "班主任二号",
            "initial_password": "TeacherPass123",
            "role_assignments": [],
        },
    )
    assert teacher.status_code == 201, teacher.text
    teacher_id = teacher.json()["id"]

    created = client.post(
        "/api/v1/admin/classes",
        headers=headers,
        json={
            "name": "高一(3)班",
            "school_id": school_id,
            "grade_id": grade_id,
            "homeroom_teacher_id": teacher_id,
        },
    )
    assert created.status_code == 201, created.text
    class_id = created.json()["id"]
    assert created.json()["homeroom_teacher_id"] == teacher_id

    teacher_token = _login(client, "homeroom2", "TeacherPass123")
    teacher_headers = {"Authorization": f"Bearer {teacher_token}"}
    classes = client.get("/api/v1/classes?limit=100", headers=teacher_headers)
    assert classes.status_code == 200, classes.text
    assert class_id in [item["id"] for item in classes.json()["items"]]

    forbidden = client.post(
        "/api/v1/admin/classes",
        headers=teacher_headers,
        json={"name": "无权限班", "school_id": school_id, "grade_id": grade_id},
    )
    assert forbidden.status_code == 403

    other_school = School(code="OTHER", name="另一学校")
    db.add(other_school)
    db.flush()
    assert db.scalar(select(Grade).where(Grade.school_id == other_school.id)) is None
    other_grade = Grade(school_id=other_school.id, name="其他年级")
    db.add(other_grade)
    db.commit()

    mismatch = client.post(
        "/api/v1/admin/classes",
        headers=headers,
        json={"name": "错配班", "school_id": school_id, "grade_id": other_grade.id},
    )
    assert mismatch.status_code == 422
