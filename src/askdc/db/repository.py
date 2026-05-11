"""
SessionRepository — the single gateway for all database operations.

INVARIANTS (enforced at review time):
  1. NEVER access a relationship attribute without selectinload() in the query.
  2. NEVER loop and issue a query per item (N+1 prevention).
  3. ALWAYS bulk-insert multiple rows with session.add_all() + single flush().
  4. format_context() is a pure function — zero database calls.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from askdc.config import settings
from askdc.db.models import AuditLog, Message, Session

log = structlog.get_logger(__name__)


class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ── Session ─────────────────────────────────────────────────────────────

    async def create_session(self, meta: dict[str, object] | None = None) -> Session:
        """Create a new session with TTL = SESSION_TTL_SECONDS from now."""
        expires_at = datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds)
        session = Session(expires_at=expires_at, meta=meta)
        self._db.add(session)
        await self._db.flush()
        log.info("session.created", session_id=str(session.id))
        return session

    async def get_session_with_messages(
        self,
        session_id: uuid.UUID,
        last_n: int | None = None,
    ) -> Session | None:
        """
        Load a Session and its Messages in TWO SQL statements issued as ONE
        logical round-trip (selectinload issues a separate SELECT … IN query,
        not a JOIN).
        Returns None if session not found.
        If last_n is provided, only the most recent N messages are retained
        in memory (slicing happens after load, not in SQL).
        """
        stmt = (
            select(Session).where(Session.id == session_id).options(selectinload(Session.messages))
        )
        result = await self._db.execute(stmt)
        session = result.scalar_one_or_none()
        if session and last_n is not None and len(session.messages) > last_n:
            session.messages = session.messages[-last_n:]
        return session

    async def get_or_create_session(
        self,
        session_id: uuid.UUID | None,
        meta: dict[str, object] | None = None,
    ) -> Session:
        """
        Return an existing active session or create a new one.
        A session is considered invalid if it doesn't exist or has expired.
        """
        if session_id is not None:
            session = await self.get_session_with_messages(
                session_id, last_n=settings.session_max_history
            )
            if session is not None and not session.is_expired():
                return session
        return await self.create_session(meta=meta)

    async def touch_session(self, session_id: uuid.UUID) -> None:
        """
        Extend TTL of an existing session by SESSION_TTL_SECONDS.

        NOTE: This method is not called by any current route. It is provided
        for future use — e.g. a `POST /session/{id}/renew` endpoint — to allow
        clients to explicitly keep a session alive without sending a chat message.
        """
        stmt = select(Session).where(Session.id == session_id)
        result = await self._db.execute(stmt)
        session = result.scalar_one_or_none()
        if session:
            session.expires_at = datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds)

    async def delete_expired_sessions(self) -> int:
        """
        Bulk-delete all expired sessions in ONE statement.
        CASCADE in the schema handles message and audit_log cleanup.
        Returns the count of deleted sessions.
        """
        stmt = delete(Session).where(Session.expires_at < datetime.now(UTC))
        result = await self._db.execute(stmt)
        count: int = result.rowcount  # type: ignore[attr-defined]
        log.info("sessions.expired_deleted", count=count)
        return count

    # ── Messages ────────────────────────────────────────────────────────────

    async def add_messages(
        self,
        session_id: uuid.UUID,
        pairs: list[tuple[str, str]],  # [(role, content), ...]
        tokens_used: int | None = None,
        sources_used: list[str] | None = None,
    ) -> list[Message]:
        """
        Bulk-insert multiple messages in ONE database round-trip.
        Always use this method for inserting user + assistant pairs together.
        """
        messages = [
            Message(
                session_id=session_id,
                role=role,
                content=content,
                tokens_used=tokens_used if role == "assistant" else None,
                sources_used=sources_used if role == "assistant" else None,
            )
            for role, content in pairs
        ]
        self._db.add_all(messages)
        await self._db.flush()
        return messages

    # ── Audit Log ───────────────────────────────────────────────────────────

    async def log_event(
        self,
        event_type: str,
        session_id: uuid.UUID | None = None,
        payload: dict[str, object] | None = None,
    ) -> None:
        """
        Write an audit log entry. Failures are logged but never re-raised —
        audit logs must never break the main request path.
        """
        try:
            entry = AuditLog(
                session_id=session_id,
                event_type=event_type,
                payload=payload or {},
            )
            self._db.add(entry)
            await self._db.flush()
        except Exception as exc:
            log.warning("audit_log.failed", event_type=event_type, error=str(exc))

    # ── Context Formatting ──────────────────────────────────────────────────

    @staticmethod
    def format_context(messages: list[Message]) -> str:
        """
        Format the last N messages into a context string for agent prompts.
        Pure function — zero database calls.
        Each message is truncated to 500 chars to keep context size bounded.
        """
        if not messages:
            return ""
        lines = []
        for msg in messages:
            prefix = "User" if msg.role == "user" else "Assistant"
            content = msg.content[:500] + "..." if len(msg.content) > 500 else msg.content
            lines.append(f"{prefix}: {content}")
        return "\n".join(lines)
