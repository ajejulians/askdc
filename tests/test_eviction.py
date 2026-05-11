"""Tests for the session eviction background task."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from askdc.utils.eviction import evict_expired_sessions, run_eviction_loop


class TestEvictExpiredSessions:
    async def test_evict_expired_sessions_runs(self) -> None:
        """Verify the eviction function runs without error."""
        with patch("askdc.utils.eviction.AsyncSessionFactory") as mock_factory:
            mock_db = AsyncMock()
            mock_factory.return_value.__aenter__.return_value = mock_db
            mock_db.execute.return_value = AsyncMock(rowcount=5)

            await evict_expired_sessions()


class TestRunEvictionLoop:
    async def test_loop_evicts_and_sleeps(self) -> None:
        """Verify the loop calls eviction and sleeps."""
        with (
            patch("askdc.utils.eviction.evict_expired_sessions", return_value=None) as mock_evict,
            patch(
                "askdc.utils.eviction.asyncio.sleep", side_effect=[None, StopAsyncIteration()]
            ) as _,
        ):
            with pytest.raises(StopAsyncIteration):
                await run_eviction_loop(interval_seconds=300)

            assert mock_evict.called

    async def test_loop_handles_errors(self) -> None:
        """Verify the loop continues after an error."""
        with (
            patch(
                "askdc.utils.eviction.evict_expired_sessions",
                side_effect=[Exception("DB error"), None],
            ) as mock_evict,
            patch(
                "askdc.utils.eviction.asyncio.sleep", side_effect=[None, StopAsyncIteration()]
            ) as _,
        ):
            with pytest.raises(StopAsyncIteration):
                await run_eviction_loop(interval_seconds=60)

            assert mock_evict.call_count == 2
