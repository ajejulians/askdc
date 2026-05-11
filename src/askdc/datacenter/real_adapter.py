"""
Phase 2: RealDataCenterAdapter — connects to the actual DataCenter API.

Implements:
  - Synchronous HTTP via httpx.Client (required by synchronous CrewAI tools)
  - Exponential backoff via tenacity
  - Circuit breaker (5 failures → 60s timeout)
  - TTL-based caching (30s power, 5m others)
"""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx
import structlog
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from askdc.config import settings
from askdc.datacenter.base import DataCenterAdapter
from askdc.schemas.datacenter import PowerMetrics, Rack, SearchResult, Server, Ticket

log = structlog.get_logger(__name__)

# ── Circuit Breaker ─────────────────────────────────────────────────────────
_circuit_failures: int = 0
_circuit_open_until: float = 0.0
_CIRCUIT_THRESHOLD: int = 5
_CIRCUIT_RESET_SECONDS: float = 60.0


def _is_circuit_open() -> bool:
    return time.monotonic() < _circuit_open_until


def _record_failure() -> None:
    global _circuit_failures, _circuit_open_until
    _circuit_failures += 1
    if _circuit_failures >= _CIRCUIT_THRESHOLD:
        _circuit_open_until = time.monotonic() + _CIRCUIT_RESET_SECONDS
        log.error(
            "dc_api.circuit_open",
            failures=_circuit_failures,
            reset_in_seconds=_CIRCUIT_RESET_SECONDS,
        )


def _record_success() -> None:
    global _circuit_failures
    _circuit_failures = 0


# ── Caching ─────────────────────────────────────────────────────────────────
_cache: dict[str, tuple[object, float]] = {}


def _get_cached(key: str, ttl: int) -> object | None:
    if key in _cache:
        val, expiry = _cache[key]
        if time.monotonic() < expiry:
            return val
        del _cache[key]
    return None


def _set_cache(key: str, val: object, ttl: int) -> None:
    _cache[key] = (val, time.monotonic() + ttl)


class RealDataCenterAdapter(DataCenterAdapter):
    def __init__(self) -> None:
        self._client = httpx.Client(
            base_url=settings.dc_api_base_url,
            headers={
                "Authorization": f"Bearer {settings.dc_api_key}",
                "Content-Type": "application/json",
                "X-Client": "ASKDC/2.0",
            },
            timeout=settings.dc_api_timeout,
            verify=True,
        )

    @retry(
        retry=retry_if_exception_type(httpx.HTTPError),
        stop=stop_after_attempt(settings.dc_api_max_retries),
        wait=wait_exponential(min=1, max=10),
        before_sleep=before_sleep_log(logging.getLogger(__name__), logging.WARNING),
        reraise=True,
    )
    def _request(
        self, method: str, path: str, params: dict[str, str] | None = None
    ) -> dict[str, Any]:
        if _is_circuit_open():
            remaining = _circuit_open_until - time.monotonic()
            raise RuntimeError(f"DC API circuit breaker open. Retry in {remaining:.0f}s.")

        try:
            resp = self._client.request(method, path, params=params or {})
            resp.raise_for_status()
            _record_success()
            return resp.json()  # type: ignore[no-any-return]
        except httpx.HTTPError:
            _record_failure()
            raise

    def list_servers(self, status_filter: str = "all") -> list[Server]:
        cache_key = f"servers:{status_filter}"
        if cached := _get_cached(cache_key, 300):
            return cached  # type: ignore[return-value]

        data = self._request("GET", "/api/v1/servers", params={"status": status_filter})
        servers = [Server.model_validate(item) for item in data.get("items", [])]
        _set_cache(cache_key, servers, 300)
        return servers

    def get_server(self, server_id: str) -> Server | None:
        try:
            data = self._request("GET", f"/api/v1/servers/{server_id}")
            return Server.model_validate(data)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise

    def list_racks(self, hall: str = "all") -> list[Rack]:
        cache_key = f"racks:{hall}"
        if cached := _get_cached(cache_key, 300):
            return cached  # type: ignore[return-value]

        data = self._request("GET", "/api/v1/racks", params={"hall": hall})
        racks = [Rack.model_validate(item) for item in data.get("items", [])]
        _set_cache(cache_key, racks, 300)
        return racks

    def list_tickets(self, status: str = "all", priority: str = "all") -> list[Ticket]:
        cache_key = f"tickets:{status}:{priority}"
        if cached := _get_cached(cache_key, 300):
            return cached  # type: ignore[return-value]

        data = self._request(
            "GET", "/api/v1/tickets", params={"status": status, "priority": priority}
        )
        tickets = [Ticket.model_validate(item) for item in data.get("items", [])]
        _set_cache(cache_key, tickets, 300)
        return tickets

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        try:
            data = self._request("GET", f"/api/v1/tickets/{ticket_id}")
            return Ticket.model_validate(data)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise

    def get_power_metrics(self, scope: str = "datacenter") -> PowerMetrics:
        cache_key = f"power:{scope}"
        if cached := _get_cached(cache_key, 30):
            return cached  # type: ignore[return-value]

        data = self._request("GET", "/api/v1/power", params={"scope": scope})
        metrics = PowerMetrics.model_validate(data)
        _set_cache(cache_key, metrics, 30)
        return metrics

    def search(self, query: str) -> list[SearchResult]:
        data = self._request("GET", "/api/v1/search", params={"q": query})
        return [SearchResult.model_validate(item) for item in data.get("items", [])]

    def close(self) -> None:
        self._client.close()
