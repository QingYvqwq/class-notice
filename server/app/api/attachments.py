from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth_context, require_csrf
from app.api.schemas import AttachmentOut
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.services.attachments import get_attachment, upload_attachment

router = APIRouter(prefix="/api/v1/attachments", tags=["Attachments"])


@router.post("", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
def upload_attachment_endpoint(
    notification_id: int = Form(...),
    notification_version: int | None = Form(default=None),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AttachmentOut:
    data = file.file.read()
    return upload_attachment(
        db,
        user=auth.user,
        notification_id=notification_id,
        notification_version=notification_version,
        filename=file.filename,
        data=data,
        settings=settings,
    )


@router.get("/{attachment_id}", response_model=AttachmentOut)
def get_attachment_endpoint(
    attachment_id: int,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> AttachmentOut:
    attachment, path = get_attachment(db, user=auth.user, attachment_id=attachment_id)
    del path
    from app.services.attachments import _attachment_payload

    return _attachment_payload(attachment)


@router.get("/{attachment_id}/content")
def download_attachment_endpoint(
    attachment_id: int,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> FileResponse:
    attachment, path = get_attachment(db, user=auth.user, attachment_id=attachment_id)
    return FileResponse(
        path,
        media_type=attachment.content_type,
        filename=attachment.original_filename,
    )
