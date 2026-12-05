from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin_audit import router as admin_audit_router
from app.api.admin_classes import router as admin_classes_router
from app.api.attachments import device_router as device_attachments_router, router as attachments_router
from app.api.admin_users import router as admin_users_router
from app.api.auth import router as auth_router
from app.api.classes import router as classes_router
from app.api.devices import router as devices_router
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.notifications import router as notifications_router
from app.api.realtime import router as realtime_router
from app.api.sync import router as sync_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware
from app.services.scheduler import run_scheduler


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        task = None
        if not settings.is_test:
            task = asyncio.create_task(run_scheduler(settings))
        try:
            yield
        finally:
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if not settings.is_test else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(RequestIdMiddleware)
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=[
                "Authorization",
                "Content-Type",
                "Idempotency-Key",
                "X-Enrollment-Secret",
                "X-CSRF-Token",
                "X-Request-ID",
            ],
        )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(admin_users_router)
    app.include_router(admin_classes_router)
    app.include_router(classes_router)
    app.include_router(devices_router)
    app.include_router(notifications_router)
    app.include_router(events_router)
    app.include_router(attachments_router)
    app.include_router(device_attachments_router)
    app.include_router(realtime_router)
    app.include_router(sync_router)
    app.include_router(admin_audit_router)
    return app


app = create_app()
