from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(tags=["Health"])


def _health_payload(status: str, checks: dict[str, str]) -> dict:
    return {
        "status": status,
        "checks": checks,
        "version": "0.1.0",
        "time": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/live")
def health_live() -> dict:
    return _health_payload("ok", {"process": "ok"})


@router.get("/health/ready")
def health_ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503,
            content=_health_payload("error", {"database": "error"}),
        )
    return _health_payload("ok", {"database": "ok"})
