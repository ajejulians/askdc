"""Abstract DataCenterAdapter — the contract all adapters must implement."""

from __future__ import annotations

from abc import ABC, abstractmethod

from askdc.schemas.datacenter import PowerMetrics, Rack, SearchResult, Server, Ticket


class DataCenterAdapter(ABC):
    @abstractmethod
    def list_servers(self, status_filter: str = "all") -> list[Server]: ...

    @abstractmethod
    def get_server(self, server_id: str) -> Server | None: ...

    @abstractmethod
    def list_racks(self, hall: str = "all") -> list[Rack]: ...

    @abstractmethod
    def list_tickets(self, status: str = "all", priority: str = "all") -> list[Ticket]: ...

    @abstractmethod
    def get_ticket(self, ticket_id: str) -> Ticket | None: ...

    @abstractmethod
    def get_power_metrics(self, scope: str = "datacenter") -> PowerMetrics: ...

    @abstractmethod
    def search(self, query: str) -> list[SearchResult]: ...
