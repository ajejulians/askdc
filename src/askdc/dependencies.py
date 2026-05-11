"""
FastAPI dependency providers.

get_session_repo() is the primary dependency — it wires an AsyncSession from
the pool into a SessionRepository and injects it into route handlers.
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from askdc.db.engine import get_db
from askdc.db.repository import SessionRepository


async def get_session_repo(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionRepository:
    """Inject a SessionRepository backed by the request-scoped DB session."""
    return SessionRepository(db)
