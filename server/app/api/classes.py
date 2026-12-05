from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth_context
from app.api.schemas import ClassOut, ClassPage
from app.db.session import get_db
from app.services.classes import get_class, list_classes

router = APIRouter(prefix="/api/v1/classes", tags=["Classes"])


@router.get("", response_model=ClassPage)
def list_classes_endpoint(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    school_id: int | None = Query(default=None),
    grade_id: int | None = Query(default=None),
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> ClassPage:
    parsed_cursor: int | None = None
    if cursor:
        try:
            parsed_cursor = int(cursor)
        except ValueError:
            parsed_cursor = None
    return list_classes(
        db,
        user=auth.user,
        cursor=parsed_cursor,
        limit=limit,
        school_id=school_id,
        grade_id=grade_id,
    )


@router.get("/{class_id}", response_model=ClassOut)
def get_class_endpoint(
    class_id: int,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> ClassOut:
    return get_class(db, user=auth.user, class_id=class_id)
