"""Tests for GET /chat/stream SSE endpoint.

Uses mocked dependencies to avoid real DB and LLM calls.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator, Generator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import pytest_asyncio

from askdc.db.models import Session as DBSession
from askdc.main import app


@pytest.fixture
def mock_repo() -> AsyncMock:
    mock = AsyncMock()
    session = DBSession(
        id=uuid.uuid4(),
        expires_at=datetime.now(UTC),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    session.messages = []
    mock.get_or_create_session.return_value = session
    mock.add_messages.return_value = []
    return mock


@pytest.fixture
def mock_nim_stream() -> Generator[AsyncMock]:
    async def _stream() -> AsyncGenerator[Any]:
        class MockChoice:
            def __init__(self, text: str):
                self.delta = type("Delta", (), {"content": text})()

        class MockChunk:
            def __init__(self, text: str):
                self.choices = [MockChoice(text)]

        for token in ["Hello", " world", " from", " stream"]:
            yield MockChunk(token)

    with patch("askdc.api.stream.nim_chat_complete") as mock:
        mock.return_value = _stream()
        yield mock


@pytest_asyncio.fixture
async def client(
    mock_repo: AsyncMock, mock_nim_stream: AsyncMock
) -> AsyncGenerator[httpx.AsyncClient]:
    app.dependency_overrides = {}
    from askdc.dependencies import get_session_repo

    app.dependency_overrides[get_session_repo] = lambda: mock_repo
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


class TestStreamEndpoint:
    async def test_stream_returns_sse(self, client: httpx.AsyncClient) -> None:
        async with client.stream(
            "GET",
            "/chat/stream?message=test+question",
        ) as response:
            assert response.status_code == 200
            assert "text/event-stream" in response.headers.get("content-type", "")

    async def _sse_events(self, client: httpx.AsyncClient, path: str) -> list[tuple[str, Any]]:
        """Parse SSE event:data pairs from a streaming response."""
        events = []
        async with client.stream("GET", path) as response:
            current_event = ""
            async for line in response.aiter_lines():
                if line.startswith("event:"):
                    current_event = line[6:].strip()
                elif line.startswith("data:"):
                    data = json.loads(line[5:])
                    events.append((current_event, data))
                    current_event = ""
                    if data.get("done"):
                        break
        return events

    async def test_stream_receives_token_events(self, client: httpx.AsyncClient) -> None:
        events = await self._sse_events(client, "/chat/stream?message=test+question")
        tokens = [data["delta"] for ev, data in events if ev == "token"]
        assert len(tokens) > 0
        assert "Hello" in "".join(tokens)

    async def test_stream_ends_with_done_event(self, client: httpx.AsyncClient) -> None:
        events = await self._sse_events(client, "/chat/stream?message=test+question")
        assert any(ev == "done" for ev, _ in events)

    async def test_stream_includes_session_id(self, client: httpx.AsyncClient) -> None:
        events = await self._sse_events(client, "/chat/stream?message=test+question")
        for _, data in events:
            sid = data.get("session_id")
            if sid:
                uuid.UUID(sid)
                return
        pytest.fail("No session_id found in stream events")

    async def test_stream_rejects_empty_message(self, client: httpx.AsyncClient) -> None:
        response = await client.get("/chat/stream?message=")
        assert response.status_code == 422

    async def test_stream_handles_session_id_param(self, client: httpx.AsyncClient) -> None:
        sid = str(uuid.uuid4())
        async with client.stream(
            "GET",
            f"/chat/stream?message=test&session_id={sid}",
        ) as response:
            assert response.status_code == 200

    async def test_stream_error_event(
        self, client: httpx.AsyncClient, mock_nim_stream: AsyncMock
    ) -> None:
        mock_nim_stream.side_effect = RuntimeError("Stream failed")
        async with client.stream(
            "GET",
            "/chat/stream?message=test+question",
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    data = json.loads(line[5:])
                    assert data.get("error") is not None
                    break
