from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import (
    DeviceBindRequest,
    DeviceEnrollmentRequest,
    DeviceEnrollmentSession,
    DeviceEnrollmentStatus,
    DeviceOut,
    DevicePage,
    DeviceTeacherGrant,
    PageMeta,
    TeacherGrantCode,
)
from app.core.audit import add_audit
from app.core.config import Settings
from app.core.errors import AppError
from app.core.rate_limit import get_enrollment_limiter
from app.models import (
    ClassroomClass,
    ClassroomDevice,
    DeviceCredential,
    DevicePairingCode,
    DeviceTeacherGrant as DeviceTeacherGrantModel,
    User,
)
from app.models.device import DeviceBindingEvent
from app.services.auth import as_utc, user_role_codes
from app.services.classes import accessible_class_ids


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _device_payload(device: ClassroomDevice) -> DeviceOut:
    return DeviceOut(
        id=device.id,
        public_id=device.public_id,
        class_id=device.class_id,
        status=device.status,  # type: ignore[arg-type]
        is_online=device.is_online,
        label=device.label,
        app_version=device.app_version,
        last_seen_at=device.last_seen_at.isoformat() if device.last_seen_at else None,
        created_at=device.created_at.isoformat(),
    )


def _enrollment_payload(
    pairing: DevicePairingCode, secret: str, qr_code: str
) -> DeviceEnrollmentSession:
    return DeviceEnrollmentSession(
        enrollment_id=pairing.public_id,
        qr_payload=f"class-notice://enroll?enrollment={pairing.public_id}&code={quote(qr_code)}",
        expires_at=pairing.expires_at.isoformat(),
        status=pairing.status,  # type: ignore[arg-type]
        enrollment_secret=secret,
    )


def _create_pairing(
    db: DbSession,
    *,
    device: ClassroomDevice,
    purpose: str,
    ttl_seconds: int,
    created_by: int | None,
    installation_id: str | None,
    class_id: int | None = None,
) -> tuple[DevicePairingCode, str, str]:
    code = secrets.token_urlsafe(24)
    secret = secrets.token_urlsafe(32)
    pairing = DevicePairingCode(
        public_id=str(uuid.uuid4()),
        code_hash=_hash(code),
        secret_hash=_hash(secret),
        installation_id=installation_id,
        purpose=purpose,
        device_id=device.id,
        class_id=class_id,
        created_by=created_by,
        expires_at=_utcnow() + timedelta(seconds=ttl_seconds),
        status="pending",
    )
    db.add(pairing)
    db.flush()
    return pairing, secret, code


def create_enrollment(
    db: DbSession,
    *,
    payload: DeviceEnrollmentRequest,
    settings: Settings,
    ip: str | None,
) -> DeviceEnrollmentSession:
    limiter = get_enrollment_limiter(
        settings.enrollment_rate_limit_attempts,
        settings.enrollment_rate_limit_window_seconds,
    )
    limiter_key = ip or "-"
    limiter.check(limiter_key)
    if settings.pairing_code_ttl_seconds is None:
        raise AppError(
            "PAIRING_POLICY_NOT_CONFIGURED",
            "配对码有效期尚未配置，无法创建配对会话",
            status_code=503,
        )

    device = ClassroomDevice(
        public_id=str(uuid.uuid4()),
        status="unbound",
        app_version=payload.app_version,
        hardware_info=payload.hardware_info,
    )
    db.add(device)
    db.flush()
    pairing, secret, code = _create_pairing(
        db,
        device=device,
        purpose="initial_bind",
        ttl_seconds=settings.pairing_code_ttl_seconds,
        created_by=None,
        installation_id=payload.installation_id,
        class_id=None,
    )
    db.add(
        DeviceBindingEvent(
            device_id=device.id,
            event_type="enrolled",
            details={"installation_id": payload.installation_id},
        )
    )
    limiter.record_event(limiter_key)
    db.commit()
    return _enrollment_payload(pairing, secret, code)


def _find_pairing(db: DbSession, enrollment_id: str) -> DevicePairingCode:
    pairing = db.scalar(select(DevicePairingCode).where(DevicePairingCode.public_id == enrollment_id))
    if pairing is None:
        raise AppError("NOT_FOUND", "配对会话不存在", status_code=404)
    return pairing


def get_enrollment_status(
    db: DbSession,
    *,
    enrollment_id: str,
    enrollment_secret: str,
) -> DeviceEnrollmentStatus:
    pairing = _find_pairing(db, enrollment_id)
    if not secrets.compare_digest(_hash(enrollment_secret), pairing.secret_hash):
        raise AppError("UNAUTHORIZED", "配对会话凭证无效", status_code=401)
    now = _utcnow()
    if pairing.status == "pending" and as_utc(pairing.expires_at) <= now:
        pairing.status = "expired"
        db.commit()
    device = db.get(ClassroomDevice, pairing.device_id) if pairing.device_id else None
    return DeviceEnrollmentStatus(
        enrollment_id=pairing.public_id,
        status=pairing.status,  # type: ignore[arg-type]
        device=_device_payload(device) if device else None,
    )


def bind_device(
    db: DbSession,
    *,
    enrollment_id: str,
    payload: DeviceBindRequest,
    user: User,
) -> DeviceOut:
    pairing = _find_pairing(db, enrollment_id)
    if not secrets.compare_digest(_hash(payload.pairing_code), pairing.code_hash):
        raise AppError("NOT_FOUND", "配对码无效", status_code=404)
    now = _utcnow()
    if pairing.status == "pending" and as_utc(pairing.expires_at) <= now:
        pairing.status = "expired"
        db.commit()
        raise AppError("EXPIRED", "配对码已过期", status_code=410)
    if pairing.status != "pending" or pairing.purpose != "initial_bind":
        raise AppError("CONFLICT", "配对码不可用", status_code=409)

    classroom = db.get(ClassroomClass, payload.class_id)
    if classroom is None:
        raise AppError("NOT_FOUND", "班级不存在", status_code=404)
    if classroom.homeroom_teacher_id != user.id:
        raise AppError("FORBIDDEN", "只有当前班主任可以首次绑定设备", status_code=403)

    device = db.get(ClassroomDevice, pairing.device_id) if pairing.device_id else None
    if device is None:
        raise AppError("NOT_FOUND", "设备不存在", status_code=404)
    if device.class_id is not None or device.status == "active":
        raise AppError("CONFLICT", "设备已经绑定", status_code=409)
    occupied = db.scalar(
        select(ClassroomDevice).where(
            ClassroomDevice.class_id == classroom.id,
            ClassroomDevice.id != device.id,
        )
    )
    if occupied is not None:
        raise AppError("CONFLICT", "该班级已绑定其他设备", status_code=409)

    device.class_id = classroom.id
    device.status = "active"
    device.bound_at = now
    device.bound_by = user.id
    device.revoked_at = None
    device.revoked_by = None
    pairing.status = "bound"
    pairing.used_at = now
    pairing.used_by = user.id
    pairing.class_id = classroom.id
    db.add(
        DeviceCredential(
            device_id=device.id,
            token_hash=pairing.secret_hash,
            credential_version=1,
            status="active",
        )
    )
    db.add(
        DeviceBindingEvent(
            device_id=device.id,
            class_id=classroom.id,
            event_type="bound",
            actor_user_id=user.id,
            details={"class_name": classroom.name},
        )
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="device.bind",
        target_type="device",
        target_id=device.id,
        scope_type="class",
        scope_id=classroom.id,
        after={"class_id": classroom.id, "device_public_id": device.public_id},
    )
    db.commit()
    return _device_payload(device)


def list_devices(
    db: DbSession,
    *,
    user: User,
    class_id: int | None = None,
    cursor: int | None = None,
    limit: int = 20,
) -> DevicePage:
    allowed = accessible_class_ids(db, user)
    statement = select(ClassroomDevice).order_by(ClassroomDevice.id).limit(limit + 1)
    if allowed is not None:
        if class_id is not None and class_id not in allowed:
            raise AppError("FORBIDDEN", "无权查看该班级设备", status_code=403)
        statement = statement.where(ClassroomDevice.class_id.in_(allowed))
    if class_id is not None:
        statement = statement.where(ClassroomDevice.class_id == class_id)
    if cursor is not None:
        statement = statement.where(ClassroomDevice.id > cursor)
    rows = db.scalars(statement).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return DevicePage(
        items=[_device_payload(row) for row in page_rows],
        page=PageMeta(
            next_cursor=str(page_rows[-1].id) if has_more and page_rows else None,
            has_more=has_more,
        ),
    )


def get_device(db: DbSession, *, user: User, device_id: int) -> DeviceOut:
    device = db.get(ClassroomDevice, device_id)
    if device is None:
        raise AppError("NOT_FOUND", "设备不存在", status_code=404)
    allowed = accessible_class_ids(db, user)
    if allowed is not None and (device.class_id is None or device.class_id not in allowed):
        raise AppError("FORBIDDEN", "无权查看该设备", status_code=403)
    return _device_payload(device)


def revoke_device(db: DbSession, *, device: ClassroomDevice, actor: User) -> DeviceOut:
    now = _utcnow()
    old_class_id = device.class_id
    device.status = "revoked"
    device.class_id = None
    device.revoked_at = now
    device.revoked_by = actor.id
    device.is_online = False
    db.execute(
        update(DeviceCredential)
        .where(DeviceCredential.device_id == device.id, DeviceCredential.status == "active")
        .values(status="revoked", revoked_at=now)
    )
    db.execute(
        update(DeviceTeacherGrantModel)
        .where(
            DeviceTeacherGrantModel.device_id == device.id,
            DeviceTeacherGrantModel.status == "active",
        )
        .values(status="revoked", revoked_at=now, revoked_by=actor.id)
    )
    db.add(
        DeviceBindingEvent(
            device_id=device.id,
            class_id=old_class_id,
            event_type="revoked",
            actor_user_id=actor.id,
        )
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="device.revoke",
        target_type="device",
        target_id=device.id,
        scope_type="class" if old_class_id else None,
        scope_id=old_class_id,
        after={"status": "revoked"},
    )
    db.commit()
    return _device_payload(device)


def create_repair_enrollment(
    db: DbSession,
    *,
    device: ClassroomDevice,
    actor: User,
    settings: Settings,
) -> DeviceEnrollmentSession:
    if settings.pairing_code_ttl_seconds is None:
        raise AppError(
            "PAIRING_POLICY_NOT_CONFIGURED",
            "配对码有效期尚未配置，无法创建配对会话",
            status_code=503,
        )
    now = _utcnow()
    old_class_id = device.class_id
    device.status = "unbound"
    device.class_id = None
    device.revoked_at = now
    device.revoked_by = actor.id
    device.is_online = False
    db.execute(
        update(DeviceCredential)
        .where(DeviceCredential.device_id == device.id, DeviceCredential.status == "active")
        .values(status="revoked", revoked_at=now)
    )
    db.execute(
        update(DeviceTeacherGrantModel)
        .where(
            DeviceTeacherGrantModel.device_id == device.id,
            DeviceTeacherGrantModel.status == "active",
        )
        .values(status="revoked", revoked_at=now, revoked_by=actor.id)
    )
    db.add(
        DeviceBindingEvent(
            device_id=device.id,
            class_id=old_class_id,
            event_type="rebound",
            actor_user_id=actor.id,
        )
    )
    pairing, secret, code = _create_pairing(
        db,
        device=device,
        purpose="initial_bind",
        ttl_seconds=settings.pairing_code_ttl_seconds,
        created_by=actor.id,
        installation_id=None,
        class_id=None,
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="device.repair.start",
        target_type="device",
        target_id=device.id,
        after={"enrollment_id": pairing.public_id},
    )
    db.commit()
    return _enrollment_payload(pairing, secret, code)


def _grant_payload(grant: DeviceTeacherGrantModel) -> DeviceTeacherGrant:
    return DeviceTeacherGrant(
        id=grant.id,
        device_id=grant.device_id,
        class_id=grant.class_id,
        teacher_user_id=grant.teacher_user_id,
        status=grant.status,  # type: ignore[arg-type]
        capabilities=grant.capabilities or [],
        granted_at=grant.granted_at.isoformat() if grant.granted_at else None,
    )


def create_teacher_grant_code(
    db: DbSession,
    *,
    device: ClassroomDevice,
    settings: Settings,
) -> TeacherGrantCode:
    if settings.pairing_code_ttl_seconds is None:
        raise AppError(
            "PAIRING_POLICY_NOT_CONFIGURED",
            "配对码有效期尚未配置，无法创建教师授权码",
            status_code=503,
        )
    if device.status != "active" or device.class_id is None:
        raise AppError("CONFLICT", "设备未处于已绑定状态", status_code=409)
    pairing, _secret, code = _create_pairing(
        db,
        device=device,
        purpose="teacher_grant",
        ttl_seconds=settings.pairing_code_ttl_seconds,
        created_by=None,
        installation_id=None,
        class_id=device.class_id,
    )
    db.commit()
    return TeacherGrantCode(
        enrollment_id=pairing.public_id,
        qr_payload=f"class-notice://teacher-grant?enrollment={pairing.public_id}&code={quote(code)}",
        expires_at=pairing.expires_at.isoformat(),
        status=pairing.status,  # type: ignore[arg-type]
    )


def grant_teacher_access(
    db: DbSession,
    *,
    enrollment_id: str,
    pairing_code: str,
    teacher: User,
) -> DeviceTeacherGrant:
    roles = set(user_role_codes(db, teacher.id))
    if not roles.intersection({"homeroom_teacher", "subject_teacher"}):
        raise AppError("FORBIDDEN", "只有教师账号可以扫码授权", status_code=403)

    pairing = _find_pairing(db, enrollment_id)
    if not secrets.compare_digest(_hash(pairing_code), pairing.code_hash):
        raise AppError("NOT_FOUND", "授权码无效", status_code=404)
    now = _utcnow()
    if pairing.status == "pending" and as_utc(pairing.expires_at) <= now:
        pairing.status = "expired"
        db.commit()
        raise AppError("EXPIRED", "授权码已过期", status_code=410)
    if pairing.status != "pending" or pairing.purpose != "teacher_grant":
        raise AppError("CONFLICT", "授权码不可用", status_code=409)
    device = db.get(ClassroomDevice, pairing.device_id) if pairing.device_id else None
    if device is None or device.status != "active" or device.class_id is None:
        raise AppError("CONFLICT", "设备不可用", status_code=409)
    if pairing.class_id != device.class_id:
        raise AppError("CONFLICT", "授权范围与设备班级不一致", status_code=409)

    existing = db.scalar(
        select(DeviceTeacherGrantModel).where(
            DeviceTeacherGrantModel.device_id == device.id,
            DeviceTeacherGrantModel.teacher_user_id == teacher.id,
            DeviceTeacherGrantModel.status == "active",
        )
    )
    if existing is not None:
        pairing.status = "bound"
        pairing.used_at = now
        pairing.used_by = teacher.id
        db.commit()
        return _grant_payload(existing)

    grant = DeviceTeacherGrantModel(
        device_id=device.id,
        class_id=device.class_id,
        teacher_user_id=teacher.id,
        granted_by=teacher.id,
        status="active",
        capabilities=["view", "confirm", "forward"],
    )
    db.add(grant)
    pairing.status = "bound"
    pairing.used_at = now
    pairing.used_by = teacher.id
    add_audit(
        db,
        actor_type="user",
        actor_id=teacher.id,
        actor_role_codes=list(roles),
        action="device.teacher_grant.grant",
        target_type="device",
        target_id=device.id,
        scope_type="class",
        scope_id=device.class_id,
        after={"teacher_user_id": teacher.id, "capabilities": grant.capabilities},
    )
    db.commit()
    return _grant_payload(grant)


def revoke_teacher_grant(
    db: DbSession,
    *,
    device: ClassroomDevice,
    teacher_user_id: int,
    actor: User,
) -> DeviceTeacherGrant:
    roles = set(user_role_codes(db, actor.id))
    is_system_admin = "system_admin" in roles
    is_homeroom = (
        device.class_id is not None
        and db.scalar(
            select(ClassroomClass.homeroom_teacher_id).where(
                ClassroomClass.id == device.class_id
            )
        )
        == actor.id
    )
    if not is_system_admin and not is_homeroom:
        raise AppError("FORBIDDEN", "无权撤销该教师设备授权", status_code=403)

    grant = db.scalar(
        select(DeviceTeacherGrantModel).where(
            DeviceTeacherGrantModel.device_id == device.id,
            DeviceTeacherGrantModel.teacher_user_id == teacher_user_id,
            DeviceTeacherGrantModel.status == "active",
        )
    )
    if grant is None:
        raise AppError("NOT_FOUND", "有效授权不存在", status_code=404)
    grant.status = "revoked"
    grant.revoked_at = _utcnow()
    grant.revoked_by = actor.id
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=list(roles),
        action="device.teacher_grant.revoke",
        target_type="device",
        target_id=device.id,
        scope_type="class",
        scope_id=device.class_id,
        after={"teacher_user_id": teacher_user_id, "status": "revoked"},
    )
    db.commit()
    return _grant_payload(grant)
