from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from factory.base import Factory
from factory.declarations import LazyAttribute, LazyFunction

from askdc.db.models import AuditLog, Message, Session


class SessionFactory(Factory[Session]):
    class Meta:
        model = Session

    expires_at: Any = LazyFunction(lambda: datetime.now(UTC) + timedelta(minutes=30))  # type: ignore[no-untyped-call]
    meta: dict[str, str] = {"user_agent": "pytest"}


class MessageFactory(Factory[Message]):
    class Meta:
        model = Message

    role: str = "user"
    content: str = "Hello mock datacenter"
    # Replaced Maybe with LazyAttribute per changelog v2.0.1
    tokens_used: Any = LazyAttribute(lambda o: 42 if o.role == "assistant" else None)  # type: ignore[no-untyped-call]
    sources_used: Any = LazyAttribute(  # type: ignore[no-untyped-call]
        lambda o: ["list_servers_tool"] if o.role == "assistant" else None
    )


class AuditLogFactory(Factory[AuditLog]):
    class Meta:
        model = AuditLog

    event_type: str = "chat_request"
    payload: dict[str, Any] = {"response_time_ms": 1500}
