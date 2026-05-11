# ASKDC — DataCenter Intelligence Platform

ASKDC (*Ask DataCenter*) is a full-stack, production-ready conversational AI platform that lets operations engineers, SRE teams, and technical management query DataCenter infrastructure data through natural language.

## Quick Start

```bash
cp .env.example .env
# Edit .env — set NVIDIA_API_KEY

uv sync
uv run alembic upgrade head
uv run uvicorn askdc.main:app --reload
```

Open http://localhost:8000 and start asking questions.

## Architecture

```
Browser (HTMX + HyperScript)
    │
    ▼
FastAPI ──► SessionRepository ──► PostgreSQL 17
    │
    ▼
CrewAI (Router → Specialist → Synthesis)
    │
    ▼
DataCenter Adapter (Mock / Real API)
```

## Key Features

- **Natural Language Q&A** — Multi-agent CrewAI pipeline with GPU-accelerated LLM (NVIDIA NIM)
- **Real-Time Streaming** — Token-by-token SSE via `sse-starlette`
- **Zero-JS UI** — HTMX 2 + HyperScript + TailwindCSS v4
- **Session Persistence** — PostgreSQL 17 with TTL eviction
- **Audit Trail** — Append-only audit logs for every interaction
- **Rate Limiting** — Per-IP throttling via `slowapi`
- **Docker Ready** — Multi-stage Dockerfile + Compose for PG + app

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.13 |
| Framework | FastAPI 0.136 |
| ORM | SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 17 |
| AI Agents | CrewAI 1.14 |
| LLM | NVIDIA NIM (Llama 3.3 70B) |
| Frontend | HTMX 2 + TailwindCSS v4 |
| Streaming | SSE (sse-starlette) |

## Project Structure

```
src/askdc/
├── main.py              # FastAPI app + lifespan
├── config.py            # Pydantic settings
├── api/                 # Route handlers
│   ├── chat.py          # POST /chat
│   ├── stream.py        # GET /chat/stream (SSE)
│   ├── pages.py         # GET /
│   ├── health.py        # GET /health, /metrics
│   ├── limiter.py       # Rate limiter singleton
│   └── router.py        # Central router
├── db/                  # Database layer
│   ├── models.py        # ORM: Session, Message, AuditLog
│   ├── engine.py        # Async engine + session factory
│   └── repository.py    # SessionRepository
├── crew/                # CrewAI orchestration
│   ├── crew.py          # ASKDCCrew
│   ├── tools.py         # DC tool wrappers
│   └── config/          # YAML agent/task configs
├── llm/                 # LLM client
│   └── nvidia_nim.py    # NIM client + retry + circuit breaker
├── datacenter/          # DC adapter layer
│   ├── base.py          # Abstract adapter
│   ├── mock_adapter.py  # Phase 1: JSON fixtures
│   ├── real_adapter.py  # Phase 2: REST API
│   └── fixtures/        # servers.json, racks.json, tickets.json
├── schemas/             # Pydantic models
│   ├── chat.py          # ChatRequest, ChatResponse, StreamEvent
│   └── datacenter.py    # Server, Rack, Ticket, PowerMetrics
└── utils/
    ├── eviction.py      # Session TTL eviction background task
    └── logging.py       # structlog configuration
```

## Environment Variables

Key settings (see `.env.example` for full list):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection string |
| `NVIDIA_API_KEY` | (required) | NVIDIA NIM API key |
| `DATACENTER_MODE` | `mock` | `mock` or `real` |
| `SESSION_TTL_SECONDS` | `1800` | Session TTL (30 min) |
| `RATE_LIMIT_CHAT` | `20/minute` | Chat endpoint rate limit |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Chat UI |
| POST | `/chat` | Send message (JSON or HTMX) |
| GET | `/chat/stream` | SSE streaming chat |
| GET | `/health` | Health check |
| GET | `/metrics` | DB pool metrics |

## Docker

```bash
docker compose -f docker/docker-compose.yml up --build
```

Runs PostgreSQL 17, applies migrations, and starts the app with hot-reload.

## RealDataCenterAdapter — Endpoint Contract

When `DATACENTER_MODE=real`, the adapter connects to a REST API at `DC_API_BASE_URL`.
The API must expose these endpoints:

| Method | Path | Description | Response Format |
|--------|------|-------------|----------------|
| GET | `/servers` | List all servers | `[{id, hostname, ip_address, status, rack_id, rack_unit, cpu_model, cpu_cores, ram_gb, storage_tb, os, workload, owner_team, last_seen}]` |
| GET | `/servers?status={filter}` | Filter servers by status | Same as above |
| GET | `/servers/{id}` | Get single server | Single server object |
| GET | `/racks` | List all racks | `[{id, hall, row, position, total_units, used_units, max_power_kw, current_power_kw, server_count}]` |
| GET | `/racks?hall={filter}` | Filter racks by hall | Same as above |
| GET | `/tickets` | List all tickets | `[{id, title, description, status, priority, category, assigned_to, created_at, updated_at, sla_due_at, resolution_notes, related_asset_id}]` |
| GET | `/tickets?status={s}&priority={p}` | Filter tickets | Same as above |
| GET | `/tickets/{id}` | Get single ticket | Single ticket object |
| GET | `/power?scope={scope}` | Get power metrics | `{scope, total_capacity_kw, current_load_kw, load_percentage, pue, cooling_load_kw, ups_status, carbon_intensity_gco2_kwh}` |
| GET | `/search?q={query}` | Full-text search | `[{type, id, title, snippet, relevance_score}]` |

**Authentication**: `Authorization: Bearer {DC_API_KEY}` header is sent on every request.
**Error handling**: Non-2xx responses return `None`/`[]`/empty defaults — the adapter never raises.

## Testing

```bash
# Run all tests (skip DB-dependent tests)
uv run pytest -m "not db"

# Run all tests including DB tests
uv run pytest

# DB tests only
uv run pytest -m db

# With coverage
uv run pytest --cov=src/askdc --cov-report=term-missing
```

## License

Internal use — MAVLANASTI
