"""
Async SQLAlchemy engine and session factory.

One engine per process. Sessions are created per-request via FastAPI DI.
pool_pre_ping=True validates connections before checkout (handles PG restarts).
expire_on_commit=False prevents lazy-loads after commit in async context.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from askdc.config import settings


def _create_engine() -> AsyncEngine:
    return create_async_engine(
        settings.database_url,
        pool_size=settings.db_pool_min_size,
        max_overflow=settings.db_pool_max_size - settings.db_pool_min_size,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
        echo=settings.db_echo,
        # NOTE: `future=True` was required in SQLAlchemy 1.4 to opt-in to 2.0
        # behaviour. In SQLAlchemy 2.0 it is the default and the parameter is
        # deprecated (accepted but ignored). Remove it when upgrading past 2.0.
        # future=True, # Removed as per changelog
    )


engine: AsyncEngine = _create_engine()

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,  # ← Critical: prevents lazy-load after commit
)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """FastAPI dependency — one AsyncSession per HTTP request."""
    async with AsyncSessionFactory() as db:
        try:
            yield db
            await db.commit()
        except Exception:
            await db.rollback()
            raise
        finally:
            await db.close()
