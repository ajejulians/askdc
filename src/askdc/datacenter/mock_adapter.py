"""Phase 1 MockDataCenterAdapter — serves data from JSON fixture files."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

from askdc.datacenter.base import DataCenterAdapter
from askdc.schemas.datacenter import PowerMetrics, Rack, SearchResult, Server, Ticket

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Power data is static and doesn't change between requests.
# Hardcoding avoids unnecessary I/O and file management.
_POWER_FIXTURES: dict[str, dict[str, object]] = {
    "datacenter": {
        "scope": "datacenter",
        "total_capacity_kw": 2000.0,
        "current_load_kw": 1340.0,
        "load_percentage": 67.0,
        "pue": 1.38,
        "cooling_load_kw": 510.0,
        "ups_status": "normal",
        "carbon_intensity_gco2_kwh": 412.0,
    },
    "hall-a": {
        "scope": "hall-a",
        "total_capacity_kw": 1000.0,
        "current_load_kw": 680.0,
        "load_percentage": 68.0,
        "pue": 1.35,
        "cooling_load_kw": 245.0,
        "ups_status": "normal",
        "carbon_intensity_gco2_kwh": 412.0,
    },
    "hall-b": {
        "scope": "hall-b",
        "total_capacity_kw": 1000.0,
        "current_load_kw": 660.0,
        "load_percentage": 66.0,
        "pue": 1.41,
        "cooling_load_kw": 265.0,
        "ups_status": "bypass",  # ← UPS in bypass — critical scenario for demos
        "carbon_intensity_gco2_kwh": 412.0,
    },
}


def _load_json(filename: str) -> list[dict[str, object]]:
    path = FIXTURES_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


class MockDataCenterAdapter(DataCenterAdapter):
    """Loads fixture data once at init. Filtering is done in-memory."""

    def __init__(self) -> None:
        self._servers = [Server.model_validate(s) for s in _load_json("servers.json")]
        self._racks = [Rack.model_validate(r) for r in _load_json("racks.json")]
        self._tickets = [Ticket.model_validate(t) for t in _load_json("tickets.json")]
        self._servers_by_id = {s.id: s for s in self._servers}
        self._tickets_by_id = {t.id: t for t in self._tickets}

    def list_servers(self, status_filter: str = "all") -> list[Server]:
        return (
            self._servers
            if status_filter == "all"
            else [s for s in self._servers if s.status == status_filter]
        )

    def get_server(self, server_id: str) -> Server | None:
        return self._servers_by_id.get(server_id)

    def list_racks(self, hall: str = "all") -> list[Rack]:
        return (
            self._racks
            if hall == "all"
            else [r for r in self._racks if r.hall.upper() == hall.upper()]
        )

    def list_tickets(self, status: str = "all", priority: str = "all") -> list[Ticket]:
        result = self._tickets
        if status != "all":
            result = [t for t in result if t.status == status]
        if priority != "all":
            result = [t for t in result if t.priority == priority]
        return result

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        return self._tickets_by_id.get(ticket_id)

    def get_power_metrics(self, scope: str = "datacenter") -> PowerMetrics:
        data = _POWER_FIXTURES.get(scope.lower(), _POWER_FIXTURES["datacenter"])
        return PowerMetrics(**data, timestamp=datetime.now(UTC))

    def search(self, query: str) -> list[SearchResult]:
        if not query.strip():
            return []
        pat = re.compile(re.escape(query.strip()), re.IGNORECASE)
        results: list[SearchResult] = []

        for s in self._servers:
            if pat.search(f"{s.hostname} {s.workload} {s.owner_team} {s.id}"):
                results.append(
                    SearchResult(
                        type="server",
                        id=s.id,
                        title=s.hostname,
                        relevance_score=0.90,
                        snippet=(
                            f"Status: {s.status} | Rak: {s.rack_id}"
                            f" | {s.workload} | Pemilik: {s.owner_team}"
                        ),
                    )
                )
        for r in self._racks:
            if pat.search(f"{r.id} {r.hall} {r.row}"):
                results.append(
                    SearchResult(
                        type="rack",
                        id=r.id,
                        title=r.id,
                        relevance_score=0.75,
                        snippet=(
                            f"Ruang: {r.hall} | {r.used_units}/{r.total_units}U"
                            f" terpakai | {r.current_power_kw:.1f}/{r.max_power_kw}kW"
                        ),
                    )
                )
        for t in self._tickets:
            if pat.search(f"{t.title} {t.description} {t.id}"):
                results.append(
                    SearchResult(
                        type="ticket",
                        id=t.id,
                        title=t.title,
                        relevance_score=0.85,
                        snippet=(
                            f"Status: {t.status} | Prioritas: {t.priority} | Kategori: {t.category}"
                        ),
                    )
                )

        results.sort(key=lambda r: r.relevance_score, reverse=True)
        return results[:10]
