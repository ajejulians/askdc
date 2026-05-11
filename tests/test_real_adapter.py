"""
Unit tests for RealDataCenterAdapter using respx.
"""

from __future__ import annotations

import re
import time
from collections.abc import Generator
from unittest.mock import patch

import httpx
import pytest
import respx

from askdc.datacenter import real_adapter
from askdc.datacenter.real_adapter import RealDataCenterAdapter
from askdc.schemas.datacenter import PowerMetrics, Server


@pytest.fixture
def adapter() -> Generator[RealDataCenterAdapter]:
    # Reset global state before each test to prevent leakage
    real_adapter._circuit_failures = 0
    real_adapter._circuit_open_until = 0.0
    real_adapter._cache = {}

    # Mock settings for faster and predictable tests
    with patch("askdc.datacenter.real_adapter.settings") as mock_settings:
        mock_settings.dc_api_base_url = "https://dc-api.test"
        mock_settings.dc_api_key = "test-key"
        mock_settings.dc_api_timeout = 5
        mock_settings.dc_api_max_retries = 1

        adapter = RealDataCenterAdapter()
        yield adapter
        adapter.close()


@respx.mock(base_url="https://dc-api.test")
def test_list_servers(respx_mock: respx.MockRouter, adapter: RealDataCenterAdapter) -> None:
    respx_mock.get(re.compile(r".*/api/v1/servers.*")).mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": "srv-001",
                        "hostname": "prod-web-01.dc.test",
                        "ip_address": "10.10.1.1",
                        "status": "online",
                        "rack_id": "RACK-A01",
                        "rack_unit": 1,
                        "cpu_model": "Intel Xeon Gold 6338",
                        "cpu_cores": 32,
                        "ram_gb": 128,
                        "storage_tb": 2.0,
                        "os": "Ubuntu 24.04 LTS",
                        "workload": "Web Front-end",
                        "owner_team": "Web-Ops",
                        "last_seen": "2026-05-11T07:11:00Z",
                        "created_at": "2024-01-15T10:00:00Z",
                    }
                ]
            },
        )
    )

    servers = adapter.list_servers()
    assert len(servers) == 1
    assert isinstance(servers[0], Server)
    assert servers[0].hostname == "prod-web-01.dc.test"


@respx.mock(base_url="https://dc-api.test")
def test_get_power_metrics(respx_mock: respx.MockRouter, adapter: RealDataCenterAdapter) -> None:
    respx_mock.get(re.compile(r".*/api/v1/power.*")).mock(
        return_value=httpx.Response(
            200,
            json={
                "scope": "datacenter",
                "total_capacity_kw": 2000.0,
                "current_load_kw": 1340.0,
                "load_percentage": 67.0,
                "pue": 1.38,
                "cooling_load_kw": 510.0,
                "ups_status": "normal",
                "carbon_intensity_gco2_kwh": 412.0,
                "timestamp": "2026-05-11T07:11:00Z",
            },
        )
    )

    metrics = adapter.get_power_metrics()
    assert isinstance(metrics, PowerMetrics)
    assert metrics.pue == 1.38


@respx.mock(base_url="https://dc-api.test")
def test_circuit_breaker(respx_mock: respx.MockRouter, adapter: RealDataCenterAdapter) -> None:
    # Mock failures using regex
    respx_mock.get(re.compile(r".*/api/v1/servers.*")).mock(return_value=httpx.Response(500))

    # Patch threshold higher than max_retries so the circuit stays closed during retries
    with patch("askdc.datacenter.real_adapter._CIRCUIT_THRESHOLD", 10):
        with pytest.raises(httpx.HTTPError):
            adapter.list_servers()

    # Now manually open the circuit and verify it blocks
    real_adapter._circuit_failures = 999
    real_adapter._circuit_open_until = time.monotonic() + 60.0
    try:
        adapter.list_servers()
        pytest.fail("Should have raised RuntimeError")
    except RuntimeError as e:
        assert "circuit breaker open" in str(e)
    real_adapter._circuit_failures = 0
    real_adapter._circuit_open_until = 0.0
