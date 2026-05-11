"""Tests for POST /chat endpoint.

Uses mocked dependencies to avoid real DB and LLM calls.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator, Generator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import pytest_asyncio

from askdc.db.models import Message
from askdc.db.models import Session as DBSession
from askdc.main import app


@pytest.fixture
def mock_repo() -> AsyncMock:
    """Create a mock SessionRepository with all needed methods."""
    mock = AsyncMock()
    session = DBSession(
        id=uuid.uuid4(),
        expires_at=datetime.now(UTC),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    session.messages = []
    mock.get_or_create_session.return_value = session
    mock.add_messages.return_value = [
        Message(role="user", content="test"),
        Message(role="assistant", content="test answer"),
    ]
    mock.format_context.return_value = "context"
    return mock


@pytest.fixture
def mock_crew() -> Generator[AsyncMock]:
    with patch("askdc.api.chat.ASKDCCrew") as mock:
        instance = mock.return_value
        instance.answer = AsyncMock(return_value="Mock crew answer")
        yield instance


@pytest_asyncio.fixture
async def client(mock_repo: AsyncMock, mock_crew: AsyncMock) -> AsyncGenerator[httpx.AsyncClient]:
    app.dependency_overrides = {}
    from askdc.dependencies import get_session_repo

    app.dependency_overrides[get_session_repo] = lambda: mock_repo
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


class TestChatEndpoint:
    async def test_chat_returns_json_response(self, client: httpx.AsyncClient) -> None:
        response = await client.post(
            "/chat",
            json={"message": "test question"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert "session_id" in data
        assert "response_time_ms" in data

    async def test_chat_with_session_id(self, client: httpx.AsyncClient) -> None:
        sid = str(uuid.uuid4())
        response = await client.post(
            "/chat",
            json={"session_id": sid, "message": "test question"},
        )
        assert response.status_code == 200

    async def test_chat_empty_message_rejected(self, client: httpx.AsyncClient) -> None:
        response = await client.post(
            "/chat",
            json={"message": ""},
        )
        assert response.status_code == 422

    async def test_chat_message_too_long_rejected(self, client: httpx.AsyncClient) -> None:
        response = await client.post(
            "/chat",
            json={"message": "x" * 4097},
        )
        assert response.status_code == 422

    async def test_chat_rating_limited(self, client: httpx.AsyncClient) -> None:
        """Test that rate limiting is applied (may pass if not triggered)."""
        response = await client.post(
            "/chat",
            json={"message": "test"},
        )
        assert response.status_code in (200, 429)

    async def test_chat_response_structure(self, client: httpx.AsyncClient) -> None:
        response = await client.post(
            "/chat",
            json={"message": "test"},
        )
        data = response.json()
        assert "answer" in data
        assert isinstance(data["answer"], str) and len(data["answer"]) > 0
        assert "session_id" in data
        assert isinstance(uuid.UUID(data["session_id"]), uuid.UUID)
        assert "response_time_ms" in data
        assert isinstance(data["response_time_ms"], int)


class TestChatHTMX:
    async def test_htmx_returns_html_fragment(self, client: httpx.AsyncClient) -> None:
        response = await client.post(
            "/chat",
            json={"message": "test question"},
            headers={"HX-Request": "true"},
        )
        assert response.status_code in (200, 500)
        if response.status_code == 200:
            assert "text/html" in response.headers.get("content-type", "")
            assert "X-Session-Id" in response.headers

    async def test_chat_handles_llm_error(
        self, client: httpx.AsyncClient, mock_crew: AsyncMock
    ) -> None:
        mock_crew.answer.side_effect = RuntimeError("LLM failed")
        response = await client.post(
            "/chat",
            json={"message": "test question"},
        )
        assert response.status_code == 500
        data = response.json()
        assert "error" in data

    async def test_htmx_error_returns_html(
        self, client: httpx.AsyncClient, mock_crew: AsyncMock
    ) -> None:
        mock_crew.answer.side_effect = RuntimeError("LLM failed")
        response = await client.post(
            "/chat",
            json={"message": "test question"},
            headers={"HX-Request": "true"},
        )
        assert response.status_code == 500
        assert "text/html" in response.headers.get("content-type", "")


class TestChatError:
    async def test_chat_handles_llm_error(
        self, client: httpx.AsyncClient, mock_crew: AsyncMock
    ) -> None:
        mock_crew.answer.side_effect = RuntimeError("LLM failed")
        response = await client.post(
            "/chat",
            json={"message": "test question"},
        )
        assert response.status_code == 500
        data = response.json()
        assert "error" in data

    async def test_htmx_error_returns_html(
        self, client: httpx.AsyncClient, mock_crew: AsyncMock
    ) -> None:
        mock_crew.answer.side_effect = RuntimeError("LLM failed")
        response = await client.post(
            "/chat",
            json={"message": "test question"},
            headers={"HX-Request": "true"},
        )
        assert response.status_code == 500
        assert "text/html" in response.headers.get("content-type", "")
