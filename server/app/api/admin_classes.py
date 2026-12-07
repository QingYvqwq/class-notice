from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, require_system_admin, require_system_admin_csrf
from app.api.schemas import ClassCreateRequest, ClassOut, ClassUpdateRequest, OrganizationOut
from app.db.session import get_db
from app.services.classes import assign_homeroom, create_class, list_organization

router = APIRouter(prefix="/api/v1/admin/classes", tags=["Classes", "Admin"])


@router.get("/organization", response_model=OrganizationOut)
def organization_endpoint(
    _: AuthContext = Depends(require_system_admin),
    db: DbSession = Depends(get_db),
) -> OrganizationOut:
    return list_organization(db)


@router.post("", response_model=ClassOut, status_code=status.HTTP_201_CREATED)
def create_class_endpoint(
    payload: ClassCreateRequest,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> ClassOut:
    return create_class(db, actor=auth.user, payload=payload)


@router.patch("/{class_id}", response_model=ClassOut)
def update_class_endpoint(
    class_id: int,
    payload: ClassUpdateRequest,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> ClassOut:
    return assign_homeroom(
        db,
        actor=auth.user,
        class_id=class_id,
        homeroom_teacher_id=payload.homeroom_teacher_id,
    )
