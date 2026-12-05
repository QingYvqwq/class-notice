from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, require_system_admin_csrf
from app.api.schemas import ClassOut, ClassUpdateRequest
from app.db.session import get_db
from app.services.classes import assign_homeroom

router = APIRouter(prefix="/api/v1/admin/classes", tags=["Classes", "Admin"])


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
