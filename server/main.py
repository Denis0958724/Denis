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
from server.address import YasnoAddressLookup
from server.api import ApiError, router
from server.api_address import router as address_router
from server.config import Settings, get_settings
from server.http_client import PoliteFetcher
from server.infer import router as infer_router
from server.outage.reports import OutageStore
from server.outage.router import OutageService
from server.outage.router import router as outage_router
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
    fetcher: PoliteFetcher | None = None,
    outage_service: OutageService | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    own_fetcher = fetcher is None

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.storage = storage or Storage(settings.db_path)
        app.state.scheduler = None
        app.state.subscribe_limiter = SlidingWindowLimiter(
            settings.subscribe_limit, settings.subscribe_window_seconds
        )
        app.state.address_limiter = SlidingWindowLimiter(settings.address_limit, settings.address_window_seconds)
        # One fetcher for polling and for address lookups: the pause per host is shared.
        shared_fetcher = fetcher or PoliteFetcher(settings)
        app.state.fetcher = shared_fetcher
        app.state.address_lookup = YasnoAddressLookup(shared_fetcher)
        # Outage monitoring. A service put into app.state before start (tests) is kept as is.
        # With an injected storage nothing is created by default, so a test never opens the
        # real database file; such an app answers 503 outage_not_configured.
        own_outage_service = False
        if getattr(app.state, "outage_service", None) is None:
            app.state.outage_service = outage_service
            if outage_service is None and storage is None:
                app.state.outage_service = OutageService(OutageStore(settings.db_path))
                own_outage_service = True
        if settings.scheduler_enabled:
            from server.scheduler import build_scheduler

            scheduler = build_scheduler(
                shared_fetcher,
                app.state.storage,
                sender or build_sender(settings),
                outage_service=app.state.outage_service,
            )
            scheduler.start()
            app.state.scheduler = scheduler
        try:
            yield
        finally:
            if app.state.scheduler is not None:
                app.state.scheduler.shutdown(wait=False)
            if own_outage_service:
                await app.state.outage_service.aclose()
            if own_fetcher:
                await shared_fetcher.aclose()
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
    app.include_router(address_router)
    app.include_router(outage_router)
    app.include_router(infer_router)
    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx writes every request address at INFO level. Address lookups carry what a person typed
# in the request address, so these lines must never reach the log.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
app = create_app()
