"""Session TTL eviction — background asyncio task."""

from __future__ import annotations

import asyncio

import structlog

from askdc.db.engine import AsyncSessionFactory
from askdc.db.repository import SessionRepository

log = structlog.get_logger(__name__)


async def evict_expired_sessions() -> None:
    """Delete all expired sessions in one bulk SQL DELETE."""
    async with AsyncSessionFactory() as db:
        repo = SessionRepository(db)
        count = await repo.delete_expired_sessions()
        await db.commit()
        log.info("eviction.complete", deleted=count)


async def run_eviction_loop(interval_seconds: int = 300) -> None:
    """Infinite loop: evict expired sessions every `interval_seconds`."""
    while True:
        try:
            await evict_expired_sessions()
        except Exception as exc:
            log.error("eviction.error", error=str(exc))
        await asyncio.sleep(interval_seconds)
