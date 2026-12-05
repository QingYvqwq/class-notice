from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, DeviceContext, get_auth_context, get_device_context
from app.api.schemas import WsTicketOut
from app.core.config import Settings, get_settings
from app.db.session import SessionLocal, get_db
from app.models import ClassroomDevice
from app.realtime.manager import manager
from app.realtime.tickets import ticket_store
from app.services.classes import accessible_class_ids

router = APIRouter(tags=["Realtime"])


@router.post("/api/v1/auth/ws-ticket", response_model=WsTicketOut)
def teacher_ws_ticket(
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WsTicketOut:
    classes = accessible_class_ids(db, auth.user)
    ticket, value = ticket_store.issue(
        kind="teacher",
        subject_id=auth.user.id,
        class_ids=classes,
        ttl_seconds=settings.ws_ticket_ttl_seconds,
    )
    return WsTicketOut(
        ticket=ticket,
        expires_at=datetime.fromtimestamp(value.expires_at, tz=timezone.utc).isoformat(),
        ws_url=settings.ws_public_url,
    )


@router.post("/api/v1/device/ws-ticket", response_model=WsTicketOut)
def device_ws_ticket(
    device: DeviceContext = Depends(get_device_context),
    settings: Settings = Depends(get_settings),
) -> WsTicketOut:
    ticket, value = ticket_store.issue(
        kind="device",
        subject_id=device.device.id,
        class_ids={device.device.class_id} if device.device.class_id else set(),
        ttl_seconds=settings.ws_ticket_ttl_seconds,
    )
    return WsTicketOut(
        ticket=ticket,
        expires_at=datetime.fromtimestamp(value.expires_at, tz=timezone.utc).isoformat(),
        ws_url=settings.ws_public_url,
    )


@router.websocket("/ws/v1")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    manager.set_loop(asyncio.get_running_loop())
    try:
        message = await websocket.receive_json()
    except Exception:
        await websocket.close(code=1008)
        return
    if not isinstance(message, dict) or message.get("type") != "auth":
        await websocket.close(code=1008)
        return
    ticket_value = ticket_store.consume(str(message.get("ticket", "")))
    if ticket_value is None:
        await websocket.close(code=1008)
        return
    await manager.connect(websocket, ticket_value.class_ids)
    await websocket.send_json(
        {
            "type": "auth.ok",
            "connection_id": str(id(websocket)),
            "server_time": datetime.now(timezone.utc).isoformat(),
            "heartbeat": {"interval_seconds": 20, "offline_after_seconds": 60, "missed_threshold": 3},
        }
    )
    try:
        while True:
            incoming = await websocket.receive_json()
            if not isinstance(incoming, dict):
                continue
            if incoming.get("type") == "heartbeat" and ticket_value.kind == "device":
                with SessionLocal() as db:
                    device = db.get(ClassroomDevice, ticket_value.subject_id)
                    if device is not None:
                        was_online = device.is_online
                        device.last_seen_at = datetime.now(timezone.utc)
                        device.is_online = True
                        db.commit()
                        if not was_online and device.class_id is not None:
                            await manager.broadcast(
                                "device.online",
                                device.class_id,
                                {"device_id": device.id, "class_id": device.class_id},
                            )
                await websocket.send_json({"type": "heartbeat.ack"})
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception:
        await manager.disconnect(websocket)
