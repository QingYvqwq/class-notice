from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import SessionLocal
from app.models import ClassroomDevice
from app.realtime.manager import manager
from app.services.notifications import publish_due_notifications

logger = logging.getLogger(__name__)


def _publish_due() -> int:
    with SessionLocal() as db:
        return publish_due_notifications(db)


def _sweep_offline(offline_after_seconds: int) -> list[tuple[int, int]]:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=offline_after_seconds)
    with SessionLocal() as db:
        devices = db.scalars(
            select(ClassroomDevice).where(
                ClassroomDevice.status == "active",
                ClassroomDevice.is_online.is_(True),
                ClassroomDevice.last_seen_at.is_not(None),
                ClassroomDevice.last_seen_at <= cutoff,
            )
        ).all()
        result = []
        for device in devices:
            device.is_online = False
            if device.class_id is not None:
                result.append((device.class_id, device.id))
        if devices:
            db.commit()
        return result


async def run_scheduler(settings: Settings) -> None:
    while True:
        try:
            await asyncio.to_thread(_publish_due)
            offline = await asyncio.to_thread(_sweep_offline, settings.offline_after_seconds)
            for class_id, device_id in offline:
                await manager.broadcast(
                    "device.offline",
                    class_id,
                    {"device_id": device_id, "class_id": class_id},
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("scheduler iteration failed")
        await asyncio.sleep(settings.scheduler_interval_seconds)
