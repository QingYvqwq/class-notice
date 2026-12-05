from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[WebSocket, set[int] | None] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket, class_ids: set[int] | None) -> None:
        self._connections[websocket] = class_ids

    async def disconnect(self, websocket: WebSocket) -> None:
        self._connections.pop(websocket, None)

    async def broadcast(self, event_type: str, class_id: int, payload: dict[str, Any], cursor: int | None = None) -> None:
        event = {
            "event_id": str(uuid.uuid4()),
            "event_type": event_type,
            "schema_version": 1,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "cursor": cursor,
            "scope": {"class_id": class_id},
            "payload": payload,
        }
        message = {"type": "event", "event": event}
        dead: list[WebSocket] = []
        for websocket, classes in list(self._connections.items()):
            if classes is not None and class_id not in classes:
                continue
            try:
                await websocket.send_json(message)
            except Exception:
                dead.append(websocket)
        for websocket in dead:
            self._connections.pop(websocket, None)

    def broadcast_sync(self, event_type: str, class_id: int, payload: dict[str, Any], cursor: int | None = None) -> None:
        loop = self._loop
        if loop is None or not loop.is_running():
            return
        asyncio.run_coroutine_threadsafe(self.broadcast(event_type, class_id, payload, cursor), loop)


manager = ConnectionManager()
