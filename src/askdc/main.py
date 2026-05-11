"""
ASKDC — FastAPI entrypoint.

Initializes the app, registers middlewares (CORS, Rate Limiting),
sets up static files, and manages the asyncio background tasks (eviction).
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from askdc.api.limiter import limiter
from askdc.api.router import api_router
from askdc.config import settings
from askdc.utils.eviction import run_eviction_loop

log = structlog.get_logger(__name__)

# Track the background eviction task so we can cancel it cleanly on shutdown
_eviction_task: asyncio.Task[None] | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Manage background tasks during app lifecycle."""
    global _eviction_task
    log.info("app.startup", env=settings.app_env)

    # Start the eviction loop in the background
    _eviction_task = asyncio.create_task(run_eviction_loop())

    yield

    # Graceful shutdown
    log.info("app.shutdown")
    if _eviction_task:
        _eviction_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await _eviction_task


app = FastAPI(
    title=settings.app_name,
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url=None,
)

# ── Middlewares ────────────────────────────────────────────────────────────

app.state.limiter = limiter


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"error": "Rate limit exceeded. Please slow down."},
    )


app.add_exception_handler(RateLimitExceeded, rate_limit_handler)  # type: ignore[arg-type]
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static Files & Routes ──────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(api_router)
