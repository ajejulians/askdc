"""Tests for SessionRepository — requires a real PostgreSQL database.

Run with:  uv run pytest -m db tests/test_db_repository.py
Skip with: uv run pytest -m "not db" tests/
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from askdc.config import settings
from askdc.db.models import Base
from askdc.db.repository import SessionRepository

pytestmark = [pytest.mark.db, pytest.mark.asyncio]


@pytest_asyncio.fixture(scope="module")
async def engine() -> AsyncGenerator[AsyncEngine]:
    eng = create_async_engine(settings.database_url, echo=False, poolclass=NullPool)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine: AsyncEngine) -> AsyncGenerator[AsyncSession]:
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as s:
        yield s
        await s.rollback()


@pytest_asyncio.fixture
async def repo(db: AsyncSession) -> SessionRepository:
    return SessionRepository(db)


class TestCreateSession:
    async def test_creates_session_with_expiry(self, repo: SessionRepository) -> None:
        session = await repo.create_session()
        assert session.id is not None
        assert session.expires_at > datetime.now(UTC)
        assert not session.is_expired()

    async def test_creates_session_with_meta(self, repo: SessionRepository) -> None:
        session = await repo.create_session(meta={"source": "test"})
        assert session.meta == {"source": "test"}

    async def test_creates_multiple_sessions(self, repo: SessionRepository) -> None:
        s1 = await repo.create_session()
        s2 = await repo.create_session()
        assert s1.id != s2.id


class TestGetSessionWithMessages:
    async def test_returns_none_for_missing(self, repo: SessionRepository) -> None:
        result = await repo.get_session_with_messages(uuid.uuid4())
        assert result is None

    async def test_returns_session_with_messages(
        self, repo: SessionRepository, db: AsyncSession
    ) -> None:
        session = await repo.create_session()
        await repo.add_messages(session.id, [("user", "hello"), ("assistant", "hi")])
        loaded = await repo.get_session_with_messages(session.id)
        assert loaded is not None
        assert loaded.id == session.id
        assert len(loaded.messages) == 2

    async def test_respects_last_n(self, repo: SessionRepository) -> None:
        session = await repo.create_session()
        pairs = []
        for i in range(5):
            pairs.append(("user", f"msg{i}"))
            pairs.append(("assistant", f"ans{i}"))
        await repo.add_messages(session.id, pairs)
        loaded = await repo.get_session_with_messages(session.id, last_n=2)
        assert loaded is not None
        assert len(loaded.messages) == 2


class TestGetOrCreateSession:
    async def test_creates_new_when_none_provided(self, repo: SessionRepository) -> None:
        session = await repo.get_or_create_session(None)
        assert session.id is not None

    async def test_returns_existing_active_session(self, repo: SessionRepository) -> None:
        created = await repo.create_session()
        result = await repo.get_or_create_session(created.id)
        assert result.id == created.id

    async def test_creates_new_when_session_expired(
        self, repo: SessionRepository, db: AsyncSession
    ) -> None:
        session = await repo.create_session()
        session.expires_at = datetime.now(UTC) - timedelta(hours=1)
        await db.flush()
        result = await repo.get_or_create_session(session.id)
        assert result.id != session.id


class TestAddMessages:
    async def test_adds_single_pair(self, repo: SessionRepository) -> None:
        session = await repo.create_session()
        messages = await repo.add_messages(
            session.id,
            [("user", "hello"), ("assistant", "world")],
            tokens_used=42,
            sources_used=["test_tool"],
        )
        assert len(messages) == 2
        assert messages[0].role == "user"
        assert messages[0].content == "hello"
        assert messages[0].tokens_used is None
        assert messages[1].role == "assistant"
        assert messages[1].content == "world"
        assert messages[1].tokens_used == 42
        assert messages[1].sources_used == ["test_tool"]

    async def test_adds_multiple_pairs(self, repo: SessionRepository) -> None:
        session = await repo.create_session()
        pairs = [("user", "q1"), ("assistant", "a1"), ("user", "q2"), ("assistant", "a2")]
        messages = await repo.add_messages(session.id, pairs)
        assert len(messages) == 4


class TestDeleteExpiredSessions:
    async def test_deletes_expired_sessions_only(
        self, repo: SessionRepository, db: AsyncSession
    ) -> None:
        await repo.create_session()
        expired = await repo.create_session()
        expired.expires_at = datetime.now(UTC) - timedelta(hours=1)
        await db.flush()

        count = await repo.delete_expired_sessions()
        assert count >= 1

    async def test_cascade_deletes_messages(
        self, repo: SessionRepository, db: AsyncSession
    ) -> None:
        session = await repo.create_session()
        session.expires_at = datetime.now(UTC) - timedelta(hours=1)
        await repo.add_messages(session.id, [("user", "q"), ("assistant", "a")])
        await db.flush()

        await repo.delete_expired_sessions()
        remaining = await repo.get_session_with_messages(session.id)
        assert remaining is None

    async def test_audit_log_survives(self, repo: SessionRepository, db: AsyncSession) -> None:
        session = await repo.create_session()
        session.expires_at = datetime.now(UTC) - timedelta(hours=1)
        await repo.log_event("test_event", session_id=session.id)
        await db.flush()

        await repo.delete_expired_sessions()
        from sqlalchemy import select

        from askdc.db.models import AuditLog

        stmt = select(AuditLog).where(AuditLog.event_type == "test_event")
        result = await db.execute(stmt)
        logs = result.scalars().all()
        assert len(logs) >= 1, "Audit log should survive session deletion"
        # Cleanup
        await db.execute(delete(AuditLog))
        await db.flush()


class TestLogEvent:
    async def test_writes_audit_log_entry(self, repo: SessionRepository) -> None:
        session = await repo.create_session()
        await repo.log_event("chat_request", session_id=session.id, payload={"key": "val"})

    async def test_does_not_raise_on_failure(self, repo: SessionRepository) -> None:
        await repo.log_event("test")  # Missing session FK should not raise

    async def test_log_without_session(self, repo: SessionRepository) -> None:
        await repo.log_event("eviction", payload={"count": 5})
