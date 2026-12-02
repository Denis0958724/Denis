"""FastAPI application. Run from the project root:

    server\\.venv\\Scripts\\python.exe -m server.cli serve --port 8000

`serve` starts uvicorn without the access log, so client IP addresses are not written anywhere.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from server import __version__
from server.api import ApiError, router
from server.config import Settings, get_settings
from server.http_client import PoliteFetcher
from server.push import PushSender, RoutingSender
from server.push.expo import ExpoPushSender
from server.ratelimit import SlidingWindowLimiter
from server.storage import Storage

logger = logging.getLogger(__name__)


def build_sender(settings: Settings) -> PushSender:
    senders: dict[str, PushSender] = {"expo": ExpoPushSender()}
    if settings.web_push_ready:
        from server.push.webpush import WebPushSender, is_valid_vapid_subject

        if is_valid_vapid_subject(settings.vapid_subject or ""):
            senders["webpush"] = WebPushSender(settings.vapid_private_key or "", settings.vapid_subject or "")
        else:
            logger.warning("web push is off: VAPID_SUBJECT must be mailto:<address> or https://<host> without a path")
    else:
        logger.info("web push is off: VAPID_PRIVATE_KEY, VAPID_PUBLIC_KEY and VAPID_SUBJECT are not all set")
    return RoutingSender(senders)


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


def create_app(
    settings: Settings | None = None,
    storage: Storage | None = None,
    sender: PushSender | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.storage = storage or Storage(settings.db_path)
        app.state.scheduler = None
        app.state.subscribe_limiter = SlidingWindowLimiter(
            settings.subscribe_limit, settings.subscribe_window_seconds
        )
        fetcher: PoliteFetcher | None = None
        if settings.scheduler_enabled:
            from server.scheduler import build_scheduler

            fetcher = PoliteFetcher(settings)
            scheduler = build_scheduler(fetcher, app.state.storage, sender or build_sender(settings))
            scheduler.start()
            app.state.scheduler = scheduler
        try:
            yield
        finally:
            if app.state.scheduler is not None:
                app.state.scheduler.shutdown(wait=False)
            if fetcher is not None:
                await fetcher.aclose()
            if storage is None:
                app.state.storage.close()

    app = FastAPI(
        title="Svitlo-Planer API",
        version=__version__,
        description="Outage schedules of Ukrainian regions in one normalized format, with change history.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _error(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(part) for part in first.get("loc", ()))
        return _error(422, "invalid_request", f"{where}: {first.get('msg', 'invalid value')}".strip(": "))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return _error(exc.status_code, code, str(exc.detail))

    app.include_router(router)
    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
app = create_app()
