"""
SQLAlchemy 2.0 ORM models — ASKDC database schema.

Design notes:
  - UUIDs as primary keys, generated server-side (gen_random_uuid)
  - lazy="raise" on all relationships → catches accidental N+1 at runtime
  - _utcnow() uses timezone.utc (datetime.utcnow() is removed in Python 3.14)
  - AuditLog is append-only — never updated or deleted manually
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    """Always-aware UTC timestamp factory. Replaces deprecated datetime.utcnow()."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Shared declarative base for all ASKDC models."""


class Session(Base):
    """
    A user chat session.

    Lifecycle:
      created → active (within TTL) → expired (evicted by background task)

    Cascade:
      DELETE session → CASCADE DELETE messages + SET NULL audit_logs.session_id
    """

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        onupdate=_utcnow,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    meta: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)

    # lazy="raise" → accessing without selectinload() raises InvalidRequestError
    messages: Mapped[list[Message]] = relationship(
        "Message",
        back_populates="session",
        cascade="all, delete-orphan",
        lazy="raise",
        order_by="Message.created_at",
    )
    # lazy="raise" → accessing without selectinload() raises InvalidRequestError
    # NOTE: cascade is intentionally NOT "delete-orphan" here — audit logs must
    # survive session deletion (the FK uses ON DELETE SET NULL). The eviction
    # bulk-DELETE goes through raw SQL and triggers the FK SET NULL rule.
    # ORM-level Session deletions are not used in this codebase.
    audit_logs: Mapped[list[AuditLog]] = relationship(
        "AuditLog",
        back_populates="session",
        cascade="save-update, merge",
        lazy="raise",
    )

    __table_args__ = (Index("ix_sessions_expires_at", "expires_at"),)

    def is_expired(self) -> bool:
        return datetime.now(UTC) >= self.expires_at

    def __repr__(self) -> str:
        return f"<Session id={self.id} expires_at={self.expires_at}>"


class Message(Base):
    """
    A single conversation turn.

    role values: 'user' | 'assistant' | 'system'
    tokens_used: populated only for assistant messages
    sources_used: list of tool names that contributed to this answer
    """

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sources_used: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        nullable=False,
    )

    session: Mapped[Session] = relationship(
        "Session",
        back_populates="messages",
        lazy="raise",
    )

    __table_args__ = (
        Index("ix_messages_session_id", "session_id"),
        Index("ix_messages_session_created", "session_id", "created_at"),
    )


class AuditLog(Base):
    """
    Append-only audit trail.

    event_type values:
      chat_request    → successful REST answer
      stream_start    → SSE stream opened
      stream_complete → SSE stream finished
      error           → any unhandled exception
      eviction        → expired session batch deleted

    session_id is nullable: audit logs survive session deletion (SET NULL).
    """

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        nullable=False,
    )

    session: Mapped[Session | None] = relationship(
        "Session",
        back_populates="audit_logs",
        lazy="raise",
    )

    __table_args__ = (
        Index("ix_audit_logs_session_id", "session_id"),
        Index("ix_audit_logs_event_type", "event_type"),
        Index("ix_audit_logs_created_at", "created_at"),
    )
