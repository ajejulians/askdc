"""Tests for MockDataCenterAdapter."""

from __future__ import annotations

from askdc.datacenter.mock_adapter import MockDataCenterAdapter
from askdc.schemas.datacenter import PowerMetrics, Rack, SearchResult, Server, Ticket


def _adapter() -> MockDataCenterAdapter:
    return MockDataCenterAdapter()


class TestListServers:
    def test_returns_all_by_default(self) -> None:
        servers = _adapter().list_servers()
        assert len(servers) == 10
        assert all(isinstance(s, Server) for s in servers)

    def test_filter_online(self) -> None:
        servers = _adapter().list_servers(status_filter="online")
        assert all(s.status == "online" for s in servers)
        assert len(servers) == 8

    def test_filter_offline(self) -> None:
        servers = _adapter().list_servers(status_filter="offline")
        assert len(servers) == 1
        assert servers[0].id == "srv-004"

    def test_filter_maintenance(self) -> None:
        servers = _adapter().list_servers(status_filter="maintenance")
        assert len(servers) == 1
        assert servers[0].id == "srv-007"

    def test_invalid_filter_returns_empty(self) -> None:
        servers = _adapter().list_servers(status_filter="nonexistent")
        assert servers == []


class TestGetServer:
    def test_returns_server_by_id(self) -> None:
        server = _adapter().get_server("srv-001")
        assert server is not None
        assert server.hostname == "prod-web-01.dc.internal"
        assert server.ip_address == "10.10.1.1"

    def test_returns_none_for_missing(self) -> None:
        assert _adapter().get_server("srv-999") is None

    def test_all_servers_have_required_fields(self) -> None:
        adapter = _adapter()
        for s in adapter._servers:  # pylint: disable=protected-access
            assert s.id
            assert s.hostname
            assert s.status in ("online", "offline", "maintenance")


class TestListRacks:
    def test_returns_all_by_default(self) -> None:
        racks = _adapter().list_racks()
        assert len(racks) == 8
        assert all(isinstance(r, Rack) for r in racks)

    def test_filter_hall_a(self) -> None:
        racks = _adapter().list_racks(hall="HALL-A")
        assert all(r.hall == "HALL-A" for r in racks)
        assert len(racks) == 4

    def test_filter_hall_b(self) -> None:
        racks = _adapter().list_racks(hall="HALL-B")
        assert all(r.hall == "HALL-B" for r in racks)
        assert len(racks) == 4

    def test_filter_case_insensitive(self) -> None:
        racks = _adapter().list_racks(hall="hall-a")
        assert len(racks) == 4


class TestListTickets:
    def test_returns_all_by_default(self) -> None:
        tickets = _adapter().list_tickets()
        assert len(tickets) == 8
        assert all(isinstance(t, Ticket) for t in tickets)

    def test_filter_by_status(self) -> None:
        tickets = _adapter().list_tickets(status="open")
        assert all(t.status == "open" for t in tickets)
        assert len(tickets) == 5

    def test_filter_by_priority(self) -> None:
        tickets = _adapter().list_tickets(priority="critical")
        assert all(t.priority == "critical" for t in tickets)
        assert len(tickets) == 1
        assert tickets[0].id == "TKT-1060"

    def test_filter_by_status_and_priority(self) -> None:
        tickets = _adapter().list_tickets(status="open", priority="high")
        assert all(t.status == "open" for t in tickets)
        assert all(t.priority == "high" for t in tickets)
        assert len(tickets) == 2


class TestGetTicket:
    def test_returns_ticket_by_id(self) -> None:
        ticket = _adapter().get_ticket("TKT-1042")
        assert ticket is not None
        assert ticket.title == "Pemeliharaan terjadwal RACK-B02 - penggantian drive NFS"

    def test_returns_none_for_missing(self) -> None:
        assert _adapter().get_ticket("TKT-9999") is None


class TestPowerMetrics:
    def test_datacenter_scope(self) -> None:
        metrics = _adapter().get_power_metrics(scope="datacenter")
        assert isinstance(metrics, PowerMetrics)
        assert metrics.total_capacity_kw == 2000.0
        assert metrics.ups_status == "normal"

    def test_hall_b_ups_bypass(self) -> None:
        metrics = _adapter().get_power_metrics(scope="hall-b")
        assert metrics.ups_status == "bypass"
        assert metrics.scope == "hall-b"

    def test_invalid_scope_falls_back_to_datacenter(self) -> None:
        metrics = _adapter().get_power_metrics(scope="nonexistent")
        assert metrics.total_capacity_kw == 2000.0


class TestSearch:
    def test_search_servers(self) -> None:
        results = _adapter().search("kubernetes")
        assert len(results) > 0
        assert any(r.type == "server" for r in results)

    def test_search_tickets(self) -> None:
        results = _adapter().search("UPS")
        assert len(results) > 0
        assert any(r.type == "ticket" for r in results)

    def test_search_racks(self) -> None:
        results = _adapter().search("HALL-A")
        assert len(results) > 0
        assert any(r.type == "rack" for r in results)

    def test_empty_query_returns_empty(self) -> None:
        assert _adapter().search("") == []

    def test_no_match_returns_empty(self) -> None:
        assert _adapter().search("zzzznonexistent") == []

    def test_max_results_ten(self) -> None:
        results = _adapter().search("a")
        assert len(results) <= 10

    def test_results_ordered_by_relevance(self) -> None:
        results = _adapter().search("a")
        scores = [r.relevance_score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_all_result_types_have_required_fields(self) -> None:
        results = _adapter().search("server")
        for r in results:
            assert isinstance(r, SearchResult)
            assert r.type in ("server", "rack", "ticket")
            assert r.id
            assert r.title
            assert 0.0 <= r.relevance_score <= 1.0
