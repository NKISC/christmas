from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .database import init_db
from .mailer import Mailer
from .routers import admin, public
from .scheduler import reveal_watcher_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(
    settings: Settings | None = None,
    mailer: Mailer | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    mail_service = mailer or Mailer(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(cfg)
        stop_event = asyncio.Event()
        watcher_task: asyncio.Task | None = None
        if cfg.reveal_check_interval_seconds > 0:
            watcher_task = asyncio.create_task(
                reveal_watcher_loop(cfg, mail_service, stop_event)
            )
        try:
            yield
        finally:
            stop_event.set()
            if watcher_task is not None:
                try:
                    await asyncio.wait_for(watcher_task, timeout=3.0)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    watcher_task.cancel()

    app = FastAPI(
        title="NKISC Christmas Gift Exchange API",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.mailer = mail_service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.get("/api/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(public.router)
    app.include_router(admin.router)
    return app


app = create_app()
