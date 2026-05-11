"""Tests for SessionRepository.format_context — pure function, no database needed."""

from __future__ import annotations

from askdc.db.models import Message
from askdc.db.repository import SessionRepository


class TestFormatContext:
    def test_empty_messages(self) -> None:
        assert SessionRepository.format_context([]) == ""

    def test_formats_messages(self) -> None:
        msg1 = Message(role="user", content="hello")
        msg2 = Message(role="assistant", content="world")
        result = SessionRepository.format_context([msg1, msg2])
        assert "User: hello" in result
        assert "Assistant: world" in result

    def test_truncates_long_content(self) -> None:
        long = "a" * 1000
        msg = Message(role="user", content=long)
        result = SessionRepository.format_context([msg])
        assert len(result) < 600
        assert result.endswith("...")
