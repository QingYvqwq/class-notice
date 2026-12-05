from __future__ import annotations

import secrets
import time
from dataclasses import dataclass


@dataclass
class WsTicket:
    kind: str
    subject_id: int
    class_ids: set[int] | None
    expires_at: float


class TicketStore:
    def __init__(self) -> None:
        self._items: dict[str, WsTicket] = {}

    def issue(self, *, kind: str, subject_id: int, class_ids: set[int] | None, ttl_seconds: int) -> tuple[str, WsTicket]:
        self._cleanup()
        token = secrets.token_urlsafe(32)
        ticket = WsTicket(
            kind=kind,
            subject_id=subject_id,
            class_ids=class_ids,
            expires_at=time.time() + ttl_seconds,
        )
        self._items[token] = ticket
        return token, ticket

    def consume(self, token: str) -> WsTicket | None:
        self._cleanup()
        return self._items.pop(token, None)

    def _cleanup(self) -> None:
        now = time.time()
        for key in [key for key, value in self._items.items() if value.expires_at <= now]:
            self._items.pop(key, None)

    def clear(self) -> None:
        self._items.clear()


ticket_store = TicketStore()
