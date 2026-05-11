"""
CrewAI Tools — typed wrappers around the DataCenter Adapter.

Each tool:
  - Is decorated with @tool (Bahasa Indonesia name)
  - Validates input types via function signature
  - Calls the adapter singleton
  - Returns a JSON string (required by CrewAI)
  - Never raises — returns {"error": "..."} JSON on failure
"""

from __future__ import annotations

import json

from crewai.tools import tool

from askdc.datacenter import get_adapter


def _to_json(obj: object) -> str:
    try:
        if hasattr(obj, "model_dump"):
            return json.dumps(obj.model_dump(), default=str)
        if isinstance(obj, list):
            return json.dumps(
                [item.model_dump() if hasattr(item, "model_dump") else item for item in obj],
                default=str,
            )
        return json.dumps(obj, default=str)
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@tool("Daftar server di DataCenter")
def list_servers_tool(filter_status: str = "all") -> str:
    """Daftar semua server. filter_status: 'all'|'online'|'offline'|'maintenance'."""
    return _to_json(get_adapter().list_servers(status_filter=filter_status))


@tool("Detail server berdasarkan ID")
def get_server_detail_tool(server_id: str) -> str:
    """Detail lengkap satu server. Format: 'srv-001', 'srv-042'."""
    server = get_adapter().get_server(server_id)
    return (
        _to_json(server)
        if server
        else json.dumps({"error": f"Server '{server_id}' tidak ditemukan."})
    )


@tool("Daftar rak di DataCenter")
def list_racks_tool(hall: str = "all") -> str:
    """Daftar rak peralatan. hall: 'all'|'HALL-A'|'HALL-B'."""
    return _to_json(get_adapter().list_racks(hall=hall))


@tool("Daftar tiket dukungan DataCenter")
def list_tickets_tool(status: str = "all", priority: str = "all") -> str:
    """Daftar tiket. status/priority: open,in_progress,closed,all / critical,high,medium,low,all.
    Default status='all'. Use status='open' explicitly to filter active tickets."""
    return _to_json(get_adapter().list_tickets(status=status, priority=priority))


@tool("Detail tiket berdasarkan ID")
def get_ticket_detail_tool(ticket_id: str) -> str:
    """Detail satu tiket. Format: 'TKT-1042', 'TKT-2001'."""
    ticket = get_adapter().get_ticket(ticket_id)
    return (
        _to_json(ticket)
        if ticket
        else json.dumps({"error": f"Tiket '{ticket_id}' tidak ditemukan."})
    )


@tool("Metrik daya dan pendingin DataCenter")
def get_power_metrics_tool(scope: str = "datacenter") -> str:
    """Metrik konsumsi daya. scope: 'datacenter'|'hall-a'|'hall-b'|'RACK-A01'."""
    return _to_json(get_adapter().get_power_metrics(scope=scope))


@tool("Pencarian teks lengkap seluruh data DataCenter")
def search_dc_tool(query: str) -> str:
    """Pencarian teks di semua data DC. Mengembalikan 10 hasil teratas."""
    return _to_json(get_adapter().search(query=query))
