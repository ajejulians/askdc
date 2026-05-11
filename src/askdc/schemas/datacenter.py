from datetime import datetime

from pydantic import BaseModel, Field


class Server(BaseModel):
    id: str
    hostname: str
    ip_address: str
    status: str  # online | offline | maintenance
    rack_id: str
    rack_unit: int
    cpu_model: str
    cpu_cores: int
    ram_gb: int
    storage_tb: float
    os: str
    workload: str
    owner_team: str
    last_seen: datetime


class Rack(BaseModel):
    id: str
    hall: str
    row: str
    position: int
    total_units: int
    used_units: int
    max_power_kw: float
    current_power_kw: float
    server_count: int


class Ticket(BaseModel):
    id: str
    title: str
    description: str
    status: str  # open | in_progress | closed
    priority: str  # critical | high | medium | low
    category: str
    assigned_to: str | None = None
    created_at: datetime
    updated_at: datetime
    sla_due_at: datetime | None = None
    resolution_notes: str | None = None
    related_asset_id: str | None = None


class PowerMetrics(BaseModel):
    scope: str
    total_capacity_kw: float
    current_load_kw: float
    load_percentage: float
    pue: float
    cooling_load_kw: float
    ups_status: str
    carbon_intensity_gco2_kwh: float
    timestamp: datetime


class SearchResult(BaseModel):
    type: str
    id: str
    title: str
    snippet: str
    relevance_score: float = Field(ge=0.0, le=1.0)
