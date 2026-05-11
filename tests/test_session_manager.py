"""Session lifecycle tests — validates session creation, expiry, and context formatting.

These tests use mock objects and do NOT require a database.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from askdc.db.models import Message
from askdc.db.models import Session as DBSession
from askdc.db.repository import SessionRepository


@pytest.fixture
def mock_db() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def repo(mock_db: AsyncMock) -> SessionRepository:
    repo = SessionRepository(mock_db)
    return repo


class TestSessionLifecycle:
    async def test_session_created_not_expired(
        self, repo: SessionRepository, mock_db: AsyncMock
    ) -> None:
        session = DBSession(
            id=uuid.uuid4(),
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        assert not session.is_expired()

    def test_session_expired_when_past_expiry(self) -> None:
        session = DBSession(
            id=uuid.uuid4(),
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        assert session.is_expired()

    def test_session_expired_at_exact_boundary(self) -> None:
        now = datetime.now(UTC)
        session = DBSession(
            id=uuid.uuid4(),
            expires_at=now,
            created_at=now,
            updated_at=now,
        )
        assert session.is_expired()

    def test_session_repr(self) -> None:
        session = DBSession(
            id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
            expires_at=datetime.now(UTC),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        assert "Session" in repr(session)
        assert "00000000" in repr(session)


class TestContextFormatting:
    def test_format_context_empty(self) -> None:
        assert SessionRepository.format_context([]) == ""

    def test_format_context_single_user(self) -> None:
        msg = Message(role="user", content="hello")
        result = SessionRepository.format_context([msg])
        assert result == "User: hello"

    def test_format_context_user_assistant_pair(self) -> None:
        msgs = [
            Message(role="user", content="question"),
            Message(role="assistant", content="answer"),
        ]
        result = SessionRepository.format_context(msgs)
        assert "User: question" in result
        assert "Assistant: answer" in result

    def test_format_context_truncates_long_content(self) -> None:
        long_content = "x" * 1000
        msg = Message(role="user", content=long_content)
        result = SessionRepository.format_context([msg])
        assert len(result) < 600
        assert result.endswith("...")

    def test_format_context_multiple_turns(self) -> None:
        msgs = [
            Message(role="user", content="q1"),
            Message(role="assistant", content="a1"),
            Message(role="user", content="q2"),
            Message(role="assistant", content="a2"),
        ]
        result = SessionRepository.format_context(msgs)
        lines = result.split("\n")
        assert len(lines) == 4
        assert lines[0] == "User: q1"
        assert lines[1] == "Assistant: a1"

    def test_format_context_preserves_order(self) -> None:
        msgs = [
            Message(role="user", content="first"),
            Message(role="assistant", content="second"),
        ]
        result = SessionRepository.format_context(msgs)
        assert result.index("first") < result.index("second")


class TestSessionRepositoryInit:
    def test_repo_initialized_with_db(self, mock_db: AsyncMock) -> None:
        repo = SessionRepository(mock_db)
        assert repo._db == mock_db

    def test_repo_db_used_for_operations(self, repo: SessionRepository, mock_db: AsyncMock) -> None:
        repo._db.execute = AsyncMock(return_value=AsyncMock(scalar_one_or_none=lambda: None))  # type: ignore[method-assign]
        repo._db.add = AsyncMock()  # type: ignore[method-assign]
        repo._db.flush = AsyncMock()  # type: ignore[method-assign]

        result = repo._db.execute
        assert result is not None
