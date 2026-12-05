from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy.orm import Session as DbSession

from app.api.deps import (
    AuthContext,
    DeviceContext,
    get_auth_context,
    get_device_context,
    require_csrf,
    require_system_admin_csrf,
)
from app.api.schemas import (
    DeviceBindRequest,
    DeviceEnrollmentRequest,
    DeviceEnrollmentSession,
    DeviceEnrollmentStatus,
    DeviceOut,
    DevicePage,
    DeviceTeacherGrant,
    DeviceTeacherGrantRequest,
    TeacherGrantCode,
)
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models import ClassroomDevice
from app.services.devices import (
    bind_device,
    create_enrollment,
    create_repair_enrollment,
    create_teacher_grant_code,
    get_device,
    get_enrollment_status,
    grant_teacher_access,
    list_devices,
    revoke_device,
    revoke_teacher_grant,
)

router = APIRouter(prefix="/api/v1", tags=["Devices"])


@router.post(
    "/device-enrollments",
    response_model=DeviceEnrollmentSession,
    status_code=status.HTTP_201_CREATED,
)
def create_device_enrollment_endpoint(
    payload: DeviceEnrollmentRequest,
    request: Request,
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DeviceEnrollmentSession:
    return create_enrollment(
        db,
        payload=payload,
        settings=settings,
        ip=request.client.host if request.client else None,
    )


@router.get("/device-enrollments/{enrollment_id}", response_model=DeviceEnrollmentStatus)
def get_device_enrollment_endpoint(
    enrollment_id: str,
    enrollment_secret: str = Header(alias="X-Enrollment-Secret"),
    db: DbSession = Depends(get_db),
) -> DeviceEnrollmentStatus:
    return get_enrollment_status(
        db,
        enrollment_id=enrollment_id,
        enrollment_secret=enrollment_secret,
    )


@router.post("/device-enrollments/{enrollment_id}/bind", response_model=DeviceOut)
def bind_device_endpoint(
    enrollment_id: str,
    payload: DeviceBindRequest,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> DeviceOut:
    return bind_device(db, enrollment_id=enrollment_id, payload=payload, user=auth.user)


@router.get("/devices", response_model=DevicePage)
def list_devices_endpoint(
    class_id: int | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> DevicePage:
    parsed_cursor: int | None = None
    if cursor:
        try:
            parsed_cursor = int(cursor)
        except ValueError:
            parsed_cursor = None
    return list_devices(
        db,
        user=auth.user,
        class_id=class_id,
        cursor=parsed_cursor,
        limit=limit,
    )


@router.get("/devices/{device_id}", response_model=DeviceOut)
def get_device_endpoint(
    device_id: int,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> DeviceOut:
    return get_device(db, user=auth.user, device_id=device_id)


@router.post("/devices/{device_id}/revoke", response_model=DeviceOut)
def revoke_device_endpoint(
    device_id: int,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> DeviceOut:
    device = db.get(ClassroomDevice, device_id)
    if device is None:
        raise AppError("NOT_FOUND", "设备不存在", status_code=404)
    return revoke_device(db, device=device, actor=auth.user)


@router.post("/devices/{device_id}/re-pair", response_model=DeviceEnrollmentSession)
def re_pair_device_endpoint(
    device_id: int,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DeviceEnrollmentSession:
    device = db.get(ClassroomDevice, device_id)
    if device is None:
        raise AppError("NOT_FOUND", "设备不存在", status_code=404)
    return create_repair_enrollment(db, device=device, actor=auth.user, settings=settings)


@router.post("/device/heartbeat", status_code=status.HTTP_204_NO_CONTENT)
def device_heartbeat_endpoint(
    _: DeviceContext = Depends(get_device_context),
) -> None:
    return None


@router.post(
    "/device/teacher-grant-codes",
    response_model=TeacherGrantCode,
    status_code=status.HTTP_201_CREATED,
)
def create_teacher_grant_code_endpoint(
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TeacherGrantCode:
    return create_teacher_grant_code(db, device=device.device, settings=settings)


@router.post(
    "/device-enrollments/{enrollment_id}/grant-teacher",
    response_model=DeviceTeacherGrant,
    status_code=status.HTTP_201_CREATED,
)
def grant_teacher_endpoint(
    enrollment_id: str,
    payload: DeviceTeacherGrantRequest,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> DeviceTeacherGrant:
    return grant_teacher_access(
        db,
        enrollment_id=enrollment_id,
        pairing_code=payload.pairing_code,
        teacher=auth.user,
    )


@router.post(
    "/devices/{device_id}/teacher-grants/{teacher_user_id}/revoke",
    response_model=DeviceTeacherGrant,
)
def revoke_teacher_grant_endpoint(
    device_id: int,
    teacher_user_id: int,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> DeviceTeacherGrant:
    device = db.get(ClassroomDevice, device_id)
    if device is None:
        raise AppError("NOT_FOUND", "设备不存在", status_code=404)
    return revoke_teacher_grant(
        db,
        device=device,
        teacher_user_id=teacher_user_id,
        actor=auth.user,
    )
