# 🖥️ ASKDC — DataCenter Intelligence Platform

<!--
  ╔══════════════════════════════════════════════════════════════════╗
  ║  ASKDC Technical Documentation — Single Source of Truth         ║
  ║  Audience : Engineers · SRE · DevOps · Technical Management     ║
  ║  Scope    : Architecture · Implementation · Operations           ║
  ╚══════════════════════════════════════════════════════════════════╝
-->

> **Version:** `2.0.0` | **Phase:** `1 – Mock DataCenter` → `2 – Real DataCenter`
> **Updated:** `2026-05-30` | **Status:** `Production-Ready (Phase 1)`

---

## 🗂️ Table of Contents

| # | Section | Description |
|---|---------|-------------|
| 1 | [Project Overview](#1-project-overview) | Purpose, scope, core capabilities, design principles |
| 2 | [Architecture](#2-architecture) | System diagrams, request lifecycle, import graph |
| 3 | [Tech Stack & Versions](#3-tech-stack--versions) | All pinned dependencies with rationale |
| 4 | [Directory Structure](#4-directory-structure) | Annotated project tree |
| 5 | [Environment Setup](#5-environment-setup) | Bootstrap, `.env`, DB init |
| 6 | [Database Layer](#6-database-layer) | Models, engine, repository, migrations |
| 7 | [NVIDIA NIM Configuration](#7-nvidia-nim-configuration) | API key, models, retry, circuit breaker |
| 8 | [CrewAI — Agents & Tasks](#8-crewai--agents--tasks) | Crew design, YAML config, tools |
| 9 | [FastAPI Application](#9-fastapi-application) | Config, routes, schemas, dependencies |
| 10 | [Frontend](#10-frontend) | HTMX, HyperScript, TailwindCSS v4, templates |
| 11 | [Session Management](#11-session-management) | PostgreSQL sessions, TTL eviction, context window |
| 12 | [DataCenter Adapter Layer](#12-datacenter-adapter-layer) | Abstract interface, mock adapter, factory |
| 13 | [SSE Streaming](#13-sse-streaming) | Why SSE, endpoint, token streaming |
| 14 | [Prompt Engineering](#14-prompt-engineering) | Classification prompt, anti-hallucination, context injection |
| 15 | [Testing Strategy](#15-testing-strategy) | Fixtures, factories, coverage targets, commands |
| 16 | [Docker & Deployment](#16-docker--deployment) | Dockerfile, Compose, local dev |
| 17 | [Performance & Scalability](#17-performance--scalability) | DB pool, LLM model selection, horizontal scaling |
| 18 | [Security](#18-security) | Key protection, input validation, rate limiting, production checklist |
| 19 | [Phase 2 Migration](#19-phase-2-migration) | What changes, real adapter, migration checklist |
| 20 | [Troubleshooting](#20-troubleshooting) | Common errors, LLM issues, import/DB fixes |
| 21 | [Architecture Decision Records](#21-architecture-decision-records) | ADR-001 to ADR-008 |
| 22 | [Operational Runbooks](#22-operational-runbooks) | High error rate, pool exhaustion, eviction, scaling, cost control |
| 23 | [Glossary](#23-glossary) | Domain-specific terms |
| A | [Appendix A — Quick Start](#appendix-a--quick-start) | Full bootstrap in < 5 min |
| B | [Appendix B — DB Schema](#appendix-b--database-schema-reference) | SQL DDL reference |
| C | [Appendix C — Fixture Data](#appendix-c--json-fixture-data) | servers, racks, tickets JSON |
| D | [Appendix D — Conversation Flow](#appendix-d--example-conversation-flow) | 3-turn example |
| E | [Appendix E — agents.yaml](#appendix-e--agentsyaml) | Full YAML (Bahasa Indonesia) |
| F | [Appendix F — tasks.yaml](#appendix-f--tasksyaml) | Full YAML (Bahasa Indonesia) |
| G | [Appendix G — Changelog](#appendix-g--changelog) | v1.3 → v2.0 delta |

---

## 1. Project Overview

### 1.1 Purpose

**ASKDC** (*Ask DataCenter*) is a full-stack, production-ready conversational intelligence platform that allows operations engineers, SRE teams, and technical management to query DataCenter infrastructure data through **natural language**.

Users type free-form questions about servers, racks, incidents, power metrics, SLAs, and cooling systems — and receive **accurate, data-grounded answers** in seconds, streamed in real time.

```
"Berapa server yang offline sekarang?"
→ "1 server offline: srv-004 (dev-app-01.dc.internal) sejak 28 Mei 2026."
```

### 1.2 Scope & Phases

| Phase | Mode | DataCenter Source | Status |
|-------|------|-------------------|--------|
| **Phase 1** | `DATACENTER_MODE=mock` | JSON fixture files (local) | ✅ Complete |
| **Phase 2** | `DATACENTER_MODE=real` | Real DC REST/gRPC/SQL APIs | 🔲 Adapter stub ready |

> **Key Insight:** Only the adapter layer changes between Phase 1 and Phase 2. All agent logic, API routes, schemas, templates, session management, and tests remain **100% identical**.

### 1.3 Core Capabilities

| Capability | Implementation | Notes |
|-----------|----------------|-------|
| Natural Language Q&A | CrewAI multi-agent pipeline | Bahasa Indonesia support |
| Multi-Agent Routing | RouterAgent → Specialist | INFRA / TICKETS / POWER / GENERAL |
| LLM Reasoning | NVIDIA NIM `llama-3.3-70b-instruct` | OpenAI-compatible API |
| Real-Time Streaming | SSE via `sse-starlette` | Token-by-token to browser |
| Zero-JS UI | HTMX + HyperScript | No React/Vue/Angular |
| REST API | `POST /chat` | For integrations, CLI, testing |
| Session Persistence | PostgreSQL 17 | UUID sessions, TTL eviction |
| Mock DataCenter | JSON fixtures | 10 servers, 8 racks, 8 tickets |
| YAML Agent Config | `agents.yaml`, `tasks.yaml` | Bahasa Indonesia, fully editable |
| Structured Logging | `structlog` | JSON (prod) / console (dev) |
| Rate Limiting | `slowapi` per-IP | 20 req/min per endpoint |
| N+1 Prevention | `selectinload` + bulk insert | Zero extra DB round-trips |

### 1.4 Design Principles

These principles are **non-negotiable** and enforced throughout the codebase:

| Principle | What It Means | How Enforced |
|-----------|--------------|--------------|
| **No Silent Failures** | Every error is caught, logged, surfaced | `try/except` + `structlog` everywhere |
| **Zero N+1 Queries** | No per-item query loops | `lazy="raise"` on all ORM relationships |
| **Adapter Isolation** | DC logic never leaks into agent/API layers | `DataCenterAdapter` abstract base class |
| **Streaming First** | SSE is the default; REST is secondary | `/chat/stream` is the primary endpoint |
| **HTML Over JSON** | HTMX receives HTML fragments, not JSON | Jinja2 partial templates |
| **YAML-First Agents** | Roles, goals, backstories in YAML | `agents.yaml`, `tasks.yaml` |
| **Twelve-Factor Config** | All config in env vars | `pydantic-settings` BaseSettings |
| **No Circular Imports** | Rate limiter lives in `api/limiter.py` | Explicit import graph (§2.4) |

---

## 2. Architecture

### 2.1 System Context Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                          BROWSER (CLIENT)                            │
│  HTMX 2.0.9 + HyperScript 0.9.14 + TailwindCSS v4.1.7              │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  hx-post → /chat           (REST  — full answer)            │    │
│  │  hx-ext="sse" → /chat/stream (SSE — token-by-token)         │    │
│  └──────────────────────────────┬──────────────────────────────┘    │
└─────────────────────────────────┼────────────────────────────────────┘
                                  │  HTTP / SSE (text/event-stream)
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    FASTAPI 0.136.1 APPLICATION                       │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │  GET /   │  │  POST /chat  │  │GET /chat/    │  │ /health    │  │
│  │ (index)  │  │  (REST)      │  │stream (SSE)  │  │ /metrics   │  │
│  └──────────┘  └──────┬───────┘  └──────┬───────┘  └────────────┘  │
│                        └────────┬─────────┘                         │
│                    ┌────────────▼────────────┐                      │
│                    │   SessionRepository      │ ← PostgreSQL 17      │
│                    └────────────┬────────────┘                      │
└─────────────────────────────────┼────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                  CREWAI 1.14.3 ORCHESTRATION                         │
│                                                                      │
│   agents.yaml (Bahasa Indonesia) ← roles, goals, backstories        │
│   tasks.yaml  (Bahasa Indonesia) ← task descriptions + outputs      │
│                                                                      │
│   ┌─────────────────────────────┐                                   │
│   │       ROUTER AGENT          │ → classifies intent               │
│   └────────┬────────────────────┘                                   │
│            │ INFRA / TICKETS / POWER / GENERAL                      │
│   ┌────────▼───────┐  ┌──────────────┐  ┌──────────────┐           │
│   │  INFRA AGENT   │  │ TICKET AGENT │  │ POWER AGENT  │           │
│   │ servers, racks │  │ incidents,   │  │ energy, PUE, │           │
│   │ (+ fallback)   │  │ SLAs, change │  │ cooling, UPS │           │
│   └────────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
│            └─────────────────┼──────────────────┘                   │
│                              │ tool call results                     │
│                   ┌──────────▼──────────┐                           │
│                   │   SYNTHESIS AGENT   │ → final answer             │
│                   └─────────────────────┘                           │
└──────────────────────────────┬───────────────────────────────────────┘
                               │  DataCenter Adapter calls
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    DATACENTER ADAPTER LAYER                          │
│  Phase 1: MockDataCenterAdapter  ←── JSON fixture files             │
│  Phase 2: RealDataCenterAdapter  ←── REST / gRPC / SQL              │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
       ┌───────────────────────┴───────────────────────┐
       ▼                                               ▼
┌─────────────────────────┐             ┌──────────────────────────────┐
│   NVIDIA NIM (LLM)      │             │   POSTGRESQL 17              │
│  integrate.api.nvidia.com│            │  sessions  messages          │
│  meta/llama-3.3-70b     │             │  audit_logs                  │
│  OpenAI-compat REST API │             └──────────────────────────────┘
└─────────────────────────┘
```

### 2.2 Request Lifecycle — REST (`POST /chat`)

```
Browser (hx-post) ──► FastAPI /chat
  │
  ├─ 1. Pydantic v2 validates ChatRequest
  ├─ 2. slowapi rate-limit check (20/min per IP)
  ├─ 3. SessionRepository.get_or_create_session()     → 1 DB query (selectinload)
  ├─ 4. SessionRepository.format_context()             → 0 DB queries (in-memory)
  ├─ 5. ASKDCCrew.answer(question, session_context)
  │       ├─ RouterAgent    → classify intent
  │       ├─ InfraAgent/TicketAgent/PowerAgent → call DC tools
  │       └─ SynthesisAgent → compose final answer
  ├─ 6. SessionRepository.add_messages([user, assistant]) → 1 DB query (bulk)
  ├─ 7. SessionRepository.log_event("chat_request")    → 1 DB query
  └─ 8. Return ChatResponse (JSON) or HTML fragment (HX-Request header)
```

### 2.3 Request Lifecycle — SSE (`GET /chat/stream`)

```
Browser (EventSource via hx-ext="sse") ──► FastAPI /chat/stream
  │
  ├─ 1. Parse query params: session_id, message
  ├─ 2. SessionRepository.get_or_create_session()     → 1 DB query
  ├─ 3. ASKDCCrew.build_enriched_prompt()             → DC adapter calls (no LLM)
  ├─ 4. nim_chat_complete(stream=True)                → opens AsyncOpenAI stream
  │       └─ Each token chunk → yield SSE event → browser renders instantly
  ├─ 5. On stream complete → SessionRepository.add_messages() → 1 DB query
  ├─ 6. SessionRepository.log_event("stream_complete") → 1 DB query
  └─ 7. Yield SSE done event → browser closes EventSource
```

> **Why SSE for streaming and full CrewAI for REST?**
> The SSE endpoint uses a lighter path (direct NIM stream + adapter calls) for lower time-to-first-token. The REST endpoint runs the full multi-agent pipeline for richer, more structured answers. Both persist session history identically.

### 2.4 Import Dependency Graph

```
main.py
  ├── api/limiter.py          ← Limiter singleton (zero deps on main.py)
  ├── api/router.py
  │     ├── api/pages.py
  │     ├── api/chat.py       ← imports api/limiter.py   ✅ no circular dep
  │     ├── api/stream.py     ← imports api/limiter.py   ✅ no circular dep
  │     └── api/health.py
  ├── db/engine.py
  ├── db/models.py
  ├── utils/eviction.py
  └── utils/logging.py
```

> ⚠️ **Critical Fix (v1.3):** `chat.py` and `stream.py` previously imported `limiter` from `main.py`, creating a circular import. Resolved by extracting to `src/askdc/api/limiter.py`. Never import from `main.py` in sub-modules.

### 2.5 Database Access Patterns

| Operation | Pattern | Round-trips |
|-----------|---------|-------------|
| Load session + messages | `selectinload(Session.messages)` | **1** |
| Bulk insert user + assistant | `session.add_all([m1, m2]); flush()` | **1** |
| Delete expired sessions | `delete(Session).where(expires_at < now)` | **1** |
| Format context string | Pure Python, no DB access | **0** |
| Write audit log | `session.add(AuditLog()); flush()` | **1** |

> **Note on `selectinload`:** SQLAlchemy's `selectinload` does NOT use a JOIN. It issues a separate `SELECT … WHERE id IN (…)` query. The total is 2 SQL statements but only **1 round-trip** from the application's perspective because both are issued before the first result is consumed. Use `joinedload` if you need a true SQL JOIN.

---

## 3. Tech Stack & Versions

> All versions are pinned in `pyproject.toml`. Bump only with full test suite validation.

### 3.1 Runtime Dependencies

| Component | Package | Version | Why This Choice |
|-----------|---------|---------|-----------------|
| Language | Python | **3.13.3** | Required for `asyncio` improvements, type system |
| Package Manager | UV | **0.11.12** | 10–100× faster than pip; lockfile support |
| Web Framework | FastAPI | **0.136.1** | Async-native, Pydantic v2, auto-docs |
| ASGI Server | Uvicorn | **0.46.0** | Production-grade, lifespan support |
| Agent Framework | CrewAI | **1.14.3** | YAML-first, multi-agent, tool calling |
| LLM Client | openai | **2.36.0** | NVIDIA NIM uses OpenAI-compatible API |
| Data Validation | Pydantic | **2.13.1** | v2 required — performance + strict types |
| Settings | pydantic-settings | **2.14.1** | Env var + `.env` with type coercion |
| DB Driver | asyncpg | **0.30.0** | Fastest async PostgreSQL driver |
| ORM | SQLAlchemy | **2.0.49** | Async ORM, 2.0 style, type-safe |
| Migrations | Alembic | **1.18.4** | Battle-tested, async-compatible |
| HTTP Client | httpx | **0.28.1** | Async HTTP for Phase 2 DC adapter |
| Templating | Jinja2 | **3.1.6** | Server-side HTML for HTMX |
| SSE | sse-starlette | **2.3.5** | `EventSourceResponse` for FastAPI |
| Rate Limiting | slowapi | **0.1.9** | Per-IP, decorator-based, FastAPI-native |
| Retry Logic | tenacity | **9.1.2** | Exponential backoff for NIM + DC calls |
| Logging | structlog | **25.3.0** | Structured JSON logs, async-safe |
| Env Config | python-dotenv | **1.1.1** | `.env` file loading |

### 3.2 Frontend (Static Assets)

| Component | Package | Version | Why |
|-----------|---------|---------|-----|
| Dynamic HTML | HTMX | **2.0.9** | Server-driven UI, zero JS build step |
| Client Logic | HyperScript | **0.9.14** | Declarative, inline client interactions |
| CSS Framework | TailwindCSS | **v4.1.7** | CSS-first, no config file required |
| Icons | Heroicons | **2.2.0** | SVG, inline, accessible |

### 3.3 Development Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| pytest | **8.4.0** | Test runner |
| pytest-asyncio | **0.26.0** | Async test support (`asyncio_mode = "auto"`) |
| pytest-postgresql | **7.1.0** | Ephemeral PostgreSQL for integration tests |
| respx | **0.22.0** | Mock `httpx` in tests |
| pytest-cov | **6.1.0** | Coverage reports |
| ruff | **0.15.12** | Linting + formatting (replaces flake8 + black + isort) |
| mypy | **1.20.0** | Static type analysis (strict mode) |
| factory-boy | **3.3.3** | Test data factories |

### 3.4 Infrastructure

| Component | Version | Purpose |
|-----------|---------|---------|
| PostgreSQL | **17.4** | Session + message + audit log persistence |
| Docker | **28.1.0** | Containerization |
| Docker Compose | **v2.35.0** | Local multi-service orchestration |

---

## 4. Directory Structure

```
askdc/
│
├── .env                              # Local secrets — ⛔ NEVER commit
├── .env.example                      # Committed template for .env
├── .gitignore
├── pyproject.toml                    # UV/PEP 517 project + all deps
├── README.md                         # Developer quickstart
├── ASKDC_DOCUMENTATION_v2_0.md       # ← This file (single source of truth)
│
├── alembic.ini                       # Alembic migration config
├── migrations/
│   ├── env.py                        # Async migration environment
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_schema.py    # sessions + messages + audit_logs
│
├── docker/
│   ├── Dockerfile                    # Multi-stage: base → dev → production
│   ├── docker-compose.yml            # App + PostgreSQL 17
│   └── postgres/
│       └── init.sql                  # pgcrypto, grants, DB defaults
│
├── static/
│   ├── css/
│   │   ├── app.css                   # TailwindCSS v4 source (custom theme)
│   │   └── output.css                # Compiled CSS (production only)
│   └── js/
│       ├── htmx.min.js               # HTMX 2.0.9
│       └── hyperscript.min.js        # HyperScript 0.9.14
│
├── templates/
│   ├── base.html                     # Base layout: TailwindCSS + HTMX + HyperScript
│   ├── index.html                    # Main chat interface
│   └── partials/
│       ├── message.html              # REST response bubble
│       ├── message_stream.html       # SSE streaming container
│       └── error.html                # Error fragment for HTMX swaps
│
├── src/
│   └── askdc/
│       ├── __init__.py
│       ├── main.py                   # FastAPI app factory + lifespan
│       ├── config.py                 # Pydantic BaseSettings (all config)
│       ├── dependencies.py           # FastAPI dependency providers
│       │
│       ├── api/
│       │   ├── __init__.py
│       │   ├── limiter.py            # ⚠️ Rate limiter singleton (avoids circular import)
│       │   ├── router.py             # Master router (assembles all sub-routers)
│       │   ├── pages.py              # GET / → index.html
│       │   ├── chat.py               # POST /chat (REST + HTMX fragment)
│       │   ├── stream.py             # GET /chat/stream (SSE)
│       │   └── health.py             # GET /health, GET /metrics
│       │
│       ├── schemas/
│       │   ├── __init__.py
│       │   ├── chat.py               # ChatRequest, ChatResponse, StreamEvent
│       │   └── datacenter.py         # Server, Rack, Ticket, PowerMetrics, SearchResult
│       │
│       ├── db/
│       │   ├── __init__.py
│       │   ├── engine.py             # Async engine + session factory
│       │   ├── models.py             # SQLAlchemy ORM models
│       │   └── repository.py         # SessionRepository (all DB access)
│       │
│       ├── crew/
│       │   ├── __init__.py
│       │   ├── crew.py               # ASKDCCrew (@CrewBase orchestrator)
│       │   ├── agents.py             # Thin re-export (CrewAI convention)
│       │   ├── tasks.py              # Thin re-export (CrewAI convention)
│       │   ├── tools.py              # CrewAI Tools wrapping DC adapter
│       │   └── config/
│       │       ├── agents.yaml       # Agent roles/goals/backstory (Bahasa Indonesia)
│       │       └── tasks.yaml        # Task descriptions + expected output (Bahasa Indonesia)
│       │
│       ├── llm/
│       │   ├── __init__.py
│       │   └── nvidia_nim.py         # NIM client + retry + circuit breaker
│       │
│       ├── datacenter/
│       │   ├── __init__.py           # Adapter factory singleton
│       │   ├── base.py               # Abstract DataCenterAdapter interface
│       │   ├── mock_adapter.py       # Phase 1: JSON fixture adapter
│       │   ├── real_adapter.py       # Phase 2: Real DC adapter stub
│       │   └── fixtures/
│       │       ├── servers.json      # 10 sample servers (mixed status)
│       │       ├── racks.json        # 8 sample racks (HALL-A + HALL-B)
│       │       └── tickets.json      # 8 sample tickets (mixed priority)
│       │                             # ⚠️ No power.json — power data is hardcoded
│       │                             #    in mock_adapter.py as _POWER_FIXTURES dict
│       └── utils/
│           ├── __init__.py
│           ├── eviction.py           # Session TTL eviction (background asyncio task)
│           ├── logging.py            # structlog configuration
│           └── pagination.py         # Cursor-based pagination helpers (Phase 2)
│
└── tests/
    ├── __init__.py
    ├── conftest.py                   # Shared fixtures: engine, DB, client, mock_crew
    ├── factories.py                  # factory-boy: SessionFactory, MessageFactory
    ├── test_api_chat.py              # POST /chat endpoint tests
    ├── test_api_stream.py            # GET /chat/stream SSE tests
    ├── test_crew.py                  # CrewAI pipeline tests (mocked LLM)
    ├── test_db_repository.py         # Repository layer tests (real test DB)
    ├── test_mock_adapter.py          # Mock DC adapter tests
    └── test_session_manager.py       # Session lifecycle tests
```

> **Note on `power.json`:** Power metrics are intentionally hardcoded in `mock_adapter.py` as `_POWER_FIXTURES`. Power readings don't change between test runs and hardcoding them reduces fixture loading complexity. In Phase 2, power data is fetched live from the real DC API.

---

## 5. Environment Setup

### 5.1 Prerequisites

```bash
# ─── Install UV (replaces pip + venv + pyenv) ────────────────────────────
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc   # or restart terminal

# Verify
uv --version       # 0.11.x+
python --version   # 3.13.x (or install below)

# Install Python 3.13 via UV
uv python install 3.13
```

### 5.2 Project Bootstrap

```bash
# ─── Create project ──────────────────────────────────────────────────────
mkdir askdc && cd askdc
uv init --python 3.13 --name askdc

# ─── Runtime dependencies ────────────────────────────────────────────────
uv add fastapi "uvicorn[standard]" "crewai>=1.14.3" "openai>=2.36.0" \
    pydantic "pydantic-settings>=2.14.1" asyncpg \
    "sqlalchemy[asyncio]>=2.0.49" alembic httpx jinja2 \
    sse-starlette slowapi tenacity structlog python-dotenv

# ─── Dev dependencies ────────────────────────────────────────────────────
uv add --dev pytest pytest-asyncio pytest-postgresql pytest-cov \
    respx factory-boy ruff mypy

# ─── Verify ──────────────────────────────────────────────────────────────
uv run python --version
uv run python -c "import fastapi, crewai, sqlalchemy; print('✅ All imports OK')"
```

### 5.3 `pyproject.toml` (Full Reference)

```toml
[project]
name        = "askdc"
version     = "2.0.0"
description = "ASKDC — DataCenter Intelligence Platform (FastAPI + CrewAI + NVIDIA NIM + PostgreSQL 17)"
readme      = "README.md"
requires-python = ">=3.13"
authors     = [{ name = "Your Team" }]

dependencies = [
    "fastapi>=0.136.1",
    "uvicorn[standard]>=0.46.0",
    "crewai>=1.14.3",
    "openai>=2.36.0",
    "pydantic>=2.13.1",
    "pydantic-settings>=2.14.1",
    "asyncpg>=0.30.0",
    "sqlalchemy[asyncio]>=2.0.49",
    "alembic>=1.18.4",
    "httpx>=0.28.1",
    "jinja2>=3.1.6",
    "sse-starlette>=2.3.5",
    "slowapi>=0.1.9",
    "tenacity>=9.1.2",
    "structlog>=25.3.0",
    "python-dotenv>=1.1.1",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.4.0",
    "pytest-asyncio>=0.26.0",
    "pytest-postgresql>=7.1.0",
    "pytest-cov>=6.1.0",
    "respx>=0.22.0",
    "factory-boy>=3.3.3",
    "ruff>=0.15.12",
    "mypy>=1.20.0",
]

[build-system]
requires      = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/askdc"]

# ─── UV ────────────────────────────────────────────────────────────
[tool.uv]
dev-dependencies = [
    "pytest>=8.4.0",
    "pytest-asyncio>=0.26.0",
    "pytest-postgresql>=7.1.0",
    "pytest-cov>=6.1.0",
    "respx>=0.22.0",
    "factory-boy>=3.3.3",
    "ruff>=0.15.12",
    "mypy>=1.20.0",
]

# ─── Ruff ──────────────────────────────────────────────────────────
[tool.ruff]
line-length    = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "ANN", "N", "S", "ASYNC"]
ignore = ["ANN101", "ANN102", "S101"]   # allow assert in tests

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S", "ANN"]

# ─── Mypy ──────────────────────────────────────────────────────────
[tool.mypy]
python_version         = "3.13"
strict                 = true
ignore_missing_imports = true
plugins                = ["pydantic.mypy", "sqlalchemy.ext.mypy.plugin"]

# ─── Pytest ────────────────────────────────────────────────────────
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths    = ["tests"]
addopts      = "-v --tb=short --cov=src/askdc --cov-report=term-missing"
markers = [
    "db: marks tests that require a real PostgreSQL connection (deselect with '-m not db')",
]
```

### 5.4 Environment Variables (`.env.example`)

```dotenv
# ─── Application ──────────────────────────────────────────────────────────
APP_NAME=ASKDC
APP_ENV=development          # development | staging | production
APP_HOST=0.0.0.0
APP_PORT=8000
APP_RELOAD=true              # ⚠️ MUST be false in production
APP_WORKERS=1                # >1 in production (set via Docker CMD)
LOG_LEVEL=INFO               # DEBUG | INFO | WARNING | ERROR
LOG_FORMAT=console           # console (dev) | json (production)

# ─── Database — PostgreSQL 17 ─────────────────────────────────────────────
DATABASE_URL=postgresql+asyncpg://askdc:askdc_secret@localhost:5432/askdc
DB_POOL_MIN_SIZE=5
DB_POOL_MAX_SIZE=20
DB_POOL_TIMEOUT=30           # Seconds to wait for a pooled connection
DB_POOL_RECYCLE=3600         # Recycle connections after 1 hour
DB_ECHO=false                # true = log all SQL statements (dev only)

# ─── NVIDIA NIM ───────────────────────────────────────────────────────────
NVIDIA_API_KEY=nvapi-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx   # Required
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_MODEL=meta/llama-3.3-70b-instruct
NVIDIA_MAX_TOKENS=2048
NVIDIA_TEMPERATURE=0.2
NVIDIA_MAX_RPM=10            # Free tier: ~10 RPM
NVIDIA_RETRY_MAX=3           # Max retries on RateLimitError
NVIDIA_RETRY_WAIT_MIN=1      # Minimum backoff seconds
NVIDIA_RETRY_WAIT_MAX=60     # Maximum backoff cap

# ─── DataCenter Adapter ───────────────────────────────────────────────────
DATACENTER_MODE=mock         # mock (Phase 1) | real (Phase 2)
DC_API_BASE_URL=             # Phase 2 only: https://dc-api.internal.company.com
DC_API_KEY=                  # Phase 2 only
DC_API_TIMEOUT=30
DC_API_MAX_RETRIES=3

# ─── Session ──────────────────────────────────────────────────────────────
SESSION_TTL_SECONDS=1800     # 30 min; eviction runs every 5 min
SESSION_MAX_HISTORY=20       # Max messages included in agent context

# ─── Rate Limiting ────────────────────────────────────────────────────────
RATE_LIMIT_CHAT=20/minute    # Per-IP on /chat and /chat/stream
RATE_LIMIT_GLOBAL=200/minute # Per-IP global across all endpoints

# ─── CORS ─────────────────────────────────────────────────────────────────
CORS_ORIGINS=http://localhost:8000,http://localhost:3000
```

### 5.5 Database Initialization

```bash
# Start PostgreSQL 17 (Docker)
docker run -d --name askdc-pg \
    -e POSTGRES_USER=askdc \
    -e POSTGRES_PASSWORD=askdc_secret \
    -e POSTGRES_DB=askdc \
    -p 5432:5432 postgres:17-alpine

# Copy and edit environment file
cp .env.example .env
# → Set NVIDIA_API_KEY=nvapi-...
# → Verify DATABASE_URL points to your PostgreSQL

# Run Alembic migrations
uv run alembic upgrade head

# Verify tables were created
uv run python -c "
import asyncio
from askdc.db.engine import engine
from sqlalchemy import text

async def check():
    async with engine.connect() as conn:
        r = await conn.execute(
            text(\"SELECT tablename FROM pg_tables WHERE schemaname='public'\")
        )
        tables = [row[0] for row in r]
        print('Tables:', tables)
        assert set(tables) == {'sessions', 'messages', 'audit_logs'}, 'Missing tables!'
        print('✅ Schema OK')

asyncio.run(check())
"
```

---

## 6. Database Layer

### 6.1 Design Goals

| Goal | Implementation |
|------|----------------|
| Durability | All session + message data in PostgreSQL; no in-memory state |
| Zero N+1 | `lazy="raise"` on all relationships; explicit `selectinload` required |
| Bulk writes | `session.add_all()` for multi-row inserts |
| TTL eviction | Background `asyncio.Task` runs every 5 min |
| Audit trail | `AuditLog` table for every question/answer pair |
| Type safety | `Mapped[T]` + `mapped_column()` throughout |

### 6.2 ORM Models (`src/askdc/db/models.py`)

```python
"""
SQLAlchemy 2.0 ORM models — ASKDC database schema.

Design notes:
  - UUIDs as primary keys, generated server-side (gen_random_uuid)
  - lazy="raise" on all relationships → catches accidental N+1 at runtime
  - _utcnow() uses timezone.utc (datetime.utcnow() is removed in Python 3.14)
  - AuditLog is append-only — never updated or deleted manually
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    """Always-aware UTC timestamp factory. Replaces deprecated datetime.utcnow()."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Shared declarative base for all ASKDC models."""


class Session(Base):
    """
    A user chat session.

    Lifecycle:
      created → active (within TTL) → expired (evicted by background task)

    Cascade:
      DELETE session → CASCADE DELETE messages + SET NULL audit_logs.session_id
    """
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    meta: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    # lazy="raise" → accessing without selectinload() raises InvalidRequestError
    messages: Mapped[list[Message]] = relationship(
        "Message", back_populates="session",
        cascade="all, delete-orphan", lazy="raise",
        order_by="Message.created_at",
    )
    # lazy="raise" → accessing without selectinload() raises InvalidRequestError
    # NOTE: cascade is intentionally NOT "delete-orphan" here — audit logs must
    # survive session deletion (the FK uses ON DELETE SET NULL). The eviction
    # bulk-DELETE goes through raw SQL and triggers the FK SET NULL rule.
    # ORM-level Session deletions are not used in this codebase.
    audit_logs: Mapped[list[AuditLog]] = relationship(
        "AuditLog", back_populates="session",
        cascade="save-update, merge", lazy="raise",
    )

    __table_args__ = (Index("ix_sessions_expires_at", "expires_at"),)

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) >= self.expires_at

    def __repr__(self) -> str:
        return f"<Session id={self.id} expires_at={self.expires_at}>"


class Message(Base):
    """
    A single conversation turn.

    role values: 'user' | 'assistant' | 'system'
    tokens_used: populated only for assistant messages
    sources_used: list of tool names that contributed to this answer
    """
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sources_used: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False,
    )

    session: Mapped[Session] = relationship(
        "Session", back_populates="messages", lazy="raise",
    )

    __table_args__ = (
        Index("ix_messages_session_id", "session_id"),
        Index("ix_messages_session_created", "session_id", "created_at"),
    )


class AuditLog(Base):
    """
    Append-only audit trail.

    event_type values:
      chat_request    → successful REST answer
      stream_start    → SSE stream opened
      stream_complete → SSE stream finished
      error           → any unhandled exception
      eviction        → expired session batch deleted

    session_id is nullable: audit logs survive session deletion (SET NULL).
    """
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False,
    )

    session: Mapped[Optional[Session]] = relationship(
        "Session", back_populates="audit_logs", lazy="raise",
    )

    __table_args__ = (
        Index("ix_audit_logs_session_id", "session_id"),
        Index("ix_audit_logs_event_type", "event_type"),
        Index("ix_audit_logs_created_at", "created_at"),
    )
```

### 6.3 Async Engine (`src/askdc/db/engine.py`)

```python
"""
Async SQLAlchemy engine and session factory.

One engine per process. Sessions are created per-request via FastAPI DI.
pool_pre_ping=True validates connections before checkout (handles PG restarts).
expire_on_commit=False prevents lazy-loads after commit in async context.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine,
)

from askdc.config import settings


def _create_engine() -> AsyncEngine:
    return create_async_engine(
        settings.database_url,
        pool_size=settings.db_pool_min_size,
        max_overflow=settings.db_pool_max_size - settings.db_pool_min_size,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
        echo=settings.db_echo,
        # NOTE: `future=True` was required in SQLAlchemy 1.4 to opt-in to 2.0
        # behaviour. In SQLAlchemy 2.0 it is the default and the parameter is
        # deprecated (accepted but ignored). Remove it when upgrading past 2.0.
        future=True,
    )


engine: AsyncEngine = _create_engine()

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,  # ← Critical: prevents lazy-load after commit
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency — one AsyncSession per HTTP request."""
    async with AsyncSessionFactory() as db:
        try:
            yield db
            await db.commit()
        except Exception:
            await db.rollback()
            raise
        finally:
            await db.close()
```

### 6.4 Session Repository (`src/askdc/db/repository.py`)

```python
"""
SessionRepository — the single gateway for all database operations.

INVARIANTS (enforced at review time):
  1. NEVER access a relationship attribute without selectinload() in the query.
  2. NEVER loop and issue a query per item (N+1 prevention).
  3. ALWAYS bulk-insert multiple rows with session.add_all() + single flush().
  4. format_context() is a pure function — zero database calls.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from askdc.config import settings
from askdc.db.models import AuditLog, Message, Session

log = structlog.get_logger(__name__)


class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ── Session ─────────────────────────────────────────────────────────────

    async def create_session(self, meta: Optional[dict] = None) -> Session:
        """Create a new session with TTL = SESSION_TTL_SECONDS from now."""
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.session_ttl_seconds
        )
        session = Session(expires_at=expires_at, meta=meta)
        self._db.add(session)
        await self._db.flush()
        log.info("session.created", session_id=str(session.id))
        return session

    async def get_session_with_messages(
        self, session_id: uuid.UUID, last_n: Optional[int] = None,
    ) -> Optional[Session]:
        """
        Load a Session and its Messages in TWO SQL statements issued as ONE
        logical round-trip (selectinload issues a separate SELECT … IN query,
        not a JOIN).
        Returns None if session not found.
        If last_n is provided, only the most recent N messages are retained
        in memory (slicing happens after load, not in SQL).
        """
        stmt = (
            select(Session)
            .where(Session.id == session_id)
            .options(selectinload(Session.messages))
        )
        result = await self._db.execute(stmt)
        session = result.scalar_one_or_none()
        if session and last_n is not None and len(session.messages) > last_n:
            session.messages = session.messages[-last_n:]
        return session

    async def get_or_create_session(
        self, session_id: Optional[uuid.UUID], meta: Optional[dict] = None,
    ) -> Session:
        """
        Return an existing active session or create a new one.
        A session is considered invalid if it doesn't exist or has expired.
        """
        if session_id is not None:
            session = await self.get_session_with_messages(
                session_id, last_n=settings.session_max_history
            )
            if session is not None and not session.is_expired():
                return session
        return await self.create_session(meta=meta)

    async def touch_session(self, session_id: uuid.UUID) -> None:
        """
        Extend TTL of an existing session by SESSION_TTL_SECONDS.

        NOTE: This method is not called by any current route. It is provided
        for future use — e.g. a `POST /session/{id}/renew` endpoint — to allow
        clients to explicitly keep a session alive without sending a chat message.
        """
        stmt = select(Session).where(Session.id == session_id)
        result = await self._db.execute(stmt)
        session = result.scalar_one_or_none()
        if session:
            session.expires_at = datetime.now(timezone.utc) + timedelta(
                seconds=settings.session_ttl_seconds
            )

    async def delete_expired_sessions(self) -> int:
        """
        Bulk-delete all expired sessions in ONE statement.
        CASCADE in the schema handles message and audit_log cleanup.
        Returns the count of deleted sessions.
        """
        stmt = delete(Session).where(Session.expires_at < datetime.now(timezone.utc))
        result = await self._db.execute(stmt)
        count: int = result.rowcount
        log.info("sessions.expired_deleted", count=count)
        return count

    # ── Messages ────────────────────────────────────────────────────────────

    async def add_messages(
        self,
        session_id: uuid.UUID,
        pairs: list[tuple[str, str]],       # [(role, content), ...]
        tokens_used: Optional[int] = None,
        sources_used: Optional[list] = None,
    ) -> list[Message]:
        """
        Bulk-insert multiple messages in ONE database round-trip.
        Always use this method for inserting user + assistant pairs together.
        """
        messages = [
            Message(
                session_id=session_id,
                role=role,
                content=content,
                tokens_used=tokens_used if role == "assistant" else None,
                sources_used=sources_used if role == "assistant" else None,
            )
            for role, content in pairs
        ]
        self._db.add_all(messages)
        await self._db.flush()
        return messages

    # ── Audit Log ───────────────────────────────────────────────────────────

    async def log_event(
        self,
        event_type: str,
        session_id: Optional[uuid.UUID] = None,
        payload: Optional[dict] = None,
    ) -> None:
        """
        Write an audit log entry. Failures are logged but never re-raised —
        audit logs must never break the main request path.
        """
        try:
            entry = AuditLog(
                session_id=session_id,
                event_type=event_type,
                payload=payload or {},
            )
            self._db.add(entry)
            await self._db.flush()
        except Exception as exc:
            log.warning("audit_log.failed", event=event_type, error=str(exc))

    # ── Context Formatting ──────────────────────────────────────────────────

    @staticmethod
    def format_context(messages: list[Message]) -> str:
        """
        Format the last N messages into a context string for agent prompts.
        Pure function — zero database calls.
        Each message is truncated to 500 chars to keep context size bounded.
        """
        if not messages:
            return ""
        lines = []
        for msg in messages:
            prefix = "User" if msg.role == "user" else "Assistant"
            content = msg.content[:500] + "..." if len(msg.content) > 500 else msg.content
            lines.append(f"{prefix}: {content}")
        return "\n".join(lines)
```

### 6.5 Alembic Configuration

**`alembic.ini`** (key settings):
```ini
[alembic]
script_location = migrations
# ⚠️ WARNING: This URL contains hardcoded credentials. In CI/CD or production,
# override it with the ALEMBIC_DATABASE_URL env var or pass --x-arg to alembic.
# Use: DATABASE_URL=$(grep DATABASE_URL .env | cut -d= -f2) uv run alembic upgrade head
sqlalchemy.url  = postgresql+asyncpg://askdc:askdc_secret@localhost:5432/askdc

[post_write_hooks]
hooks           = ruff
ruff.type       = exec
ruff.executable = %(here)s/.venv/bin/ruff
ruff.options    = --fix REVISION_SCRIPT_FILENAME
```

**`migrations/env.py`** uses `async_engine_from_config` and `asyncio.run()` for fully async migrations.

**Common Alembic Commands:**
```bash
uv run alembic upgrade head          # Apply all migrations
uv run alembic downgrade -1          # Roll back one migration
uv run alembic revision --autogenerate -m "add_field_x"  # Generate migration
uv run alembic history               # Show migration history
uv run alembic current               # Show current revision
```

---

## 7. NVIDIA NIM Configuration

### 7.1 API Key Setup

```
1. Go to: https://build.nvidia.com
2. Sign In (free NVIDIA account)
3. API Keys → Generate Key
4. Key always starts with: nvapi-
5. Free Tier limits: ~1,000 calls/month · ~10 RPM
```

### 7.2 Available Free Models (May 2026)

| Model | Model ID | Context | Recommended For |
|-------|----------|---------|-----------------|
| **Llama 3.3 70B Instruct** | `meta/llama-3.3-70b-instruct` | 128k | **Production** — best reasoning |
| Llama 3.1 8B Instruct | `meta/llama-3.1-8b-instruct` | 128k | **Development** — saves credits |
| Mistral 7B Instruct | `mistralai/mistral-7b-instruct-v0.3` | 32k | Fast instruction following |
| DeepSeek R1 | `deepseek-ai/deepseek-r1` | 64k | Complex multi-step reasoning |
| Qwen2.5 72B Instruct | `qwen/qwen2.5-72b-instruct` | 128k | Multilingual + strong reasoning |

> **Pro Tip:** Set `NVIDIA_MODEL=meta/llama-3.1-8b-instruct` during development to save free-tier credits. Switch to `meta/llama-3.3-70b-instruct` before demo or production.

### 7.3 NIM Client with Retry & Circuit Breaker (`src/askdc/llm/nvidia_nim.py`)

```python
"""
NVIDIA NIM LLM client.

Patterns implemented:
  - Singleton via @lru_cache → one AsyncOpenAI instance per process
  - Exponential backoff via tenacity → handles 429 RateLimitError
  - Circuit breaker → after 5 consecutive failures, fast-fail for 60s
  - Key masking → never logs the full API key
"""

from __future__ import annotations

import logging
import time
from functools import lru_cache

import structlog
from openai import APIStatusError, AsyncOpenAI, RateLimitError
from tenacity import (
    before_sleep_log, retry, retry_if_exception_type,
    stop_after_attempt, wait_exponential,
)

from askdc.config import settings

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
        log.error("nim.circuit_open", failures=_circuit_failures,
                  reset_in_seconds=_CIRCUIT_RESET_SECONDS)


def _record_success() -> None:
    global _circuit_failures
    _circuit_failures = 0


@lru_cache(maxsize=1)
def get_nvidia_nim_client() -> AsyncOpenAI:
    """Return the singleton AsyncOpenAI v2.x client pointing at NVIDIA NIM."""
    prefix = settings.nvidia_api_key[:8] + "..."
    log.info("nim.client_init", key_prefix=prefix, model=settings.nvidia_model)
    return AsyncOpenAI(
        api_key=settings.nvidia_api_key,
        base_url=settings.nvidia_base_url,
        timeout=60.0,
        max_retries=0,   # tenacity handles retries
    )


def get_crewai_llm() -> dict[str, object]:
    """
    Return CrewAI-compatible LLM config dict for Agent(llm=...).
    max_rpm enforces the free-tier rate limit at the agent level.
    """
    return {
        "model":       f"openai/{settings.nvidia_model}",
        "api_key":     settings.nvidia_api_key,
        "base_url":    settings.nvidia_base_url,
        "temperature": settings.nvidia_temperature,
        "max_tokens":  settings.nvidia_max_tokens,
        "max_rpm":     settings.nvidia_max_rpm,
    }


@retry(
    retry=retry_if_exception_type(RateLimitError),
    stop=stop_after_attempt(settings.nvidia_retry_max),
    wait=wait_exponential(
        min=settings.nvidia_retry_wait_min,
        max=settings.nvidia_retry_wait_max,
    ),
    before_sleep=before_sleep_log(logging.getLogger(__name__), logging.WARNING),
    reraise=True,
)
async def nim_chat_complete(
    messages: list[dict],
    stream: bool = False,
    **kwargs: object,
) -> object:
    """
    Call NVIDIA NIM with retry + circuit breaker.
    Raises RuntimeError immediately if circuit breaker is open.
    """
    if _is_circuit_open():
        remaining = _circuit_open_until - time.monotonic()
        raise RuntimeError(
            f"NIM circuit breaker open. Retry in {remaining:.0f}s."
        )
    client = get_nvidia_nim_client()
    try:
        response = await client.chat.completions.create(
            model=settings.nvidia_model,
            messages=messages,
            stream=stream,
            max_tokens=settings.nvidia_max_tokens,
            temperature=settings.nvidia_temperature,
            **kwargs,
        )
        _record_success()
        return response
    except (RateLimitError, APIStatusError):
        _record_failure()
        raise
```

---

## 8. CrewAI — Agents & Tasks

### 8.1 Crew Architecture

```
ASKDCCrew (@CrewBase, Sequential Process)
│
├── config/agents.yaml → roles, goals, backstories (Bahasa Indonesia)
├── config/tasks.yaml  → task descriptions + expected output (Bahasa Indonesia)
│
├── RouterAgent      → Classifies: INFRA | TICKETS | POWER | GENERAL
│
├── InfraAgent       → Servers, racks, hardware queries + ALL tools (fallback investigator)
├── TicketAgent      → Incidents, SLAs, change requests (tickets tools)
├── PowerAgent       → Energy, PUE, cooling, UPS (power metrics tool)
│
└── SynthesisAgent   → Assembles final, formatted, citation-backed answer
```

**Sequential flow:** `classify_task` → `investigate_task` → `synthesize_task`

The `InfraAgent` is the **universal investigator** — it has access to all 7 tools and handles any domain classification via its tool set. This simplifies the task graph without sacrificing coverage.

### 8.2 Crew Execution Flow & Thread Pool

Because CrewAI's `crew().kickoff()` is synchronous and CPU-bound, it must **never** run on the asyncio event loop directly. The `ASKDCCrew.answer()` method offloads it to a `ThreadPoolExecutor`:

```
FastAPI async handler
  └─ asyncio.wait_for(
       loop.run_in_executor(_executor, crew._run_sync, ...),
       timeout=120.0
     )
       └─ Thread (from pool) → crew().kickoff() → LLM calls (sync)
```

The thread pool is sized at `max_workers=4` by default. In production with `APP_WORKERS > 1`, tune this to match the worker count:

```python
# In crew.py — tune to APP_WORKERS * 1 (not CPU count, since threads block on IO)
_executor = ThreadPoolExecutor(
    max_workers=int(os.getenv("APP_WORKERS", 4)),
    thread_name_prefix="crewai"
)
```

> ⚠️ **Race condition note:** `_executor` is a module-level singleton. If the application spawns multiple processes (Uvicorn `--workers`), each process gets its own pool — this is correct and expected behaviour. Do NOT share the executor across processes.

### 8.3 Crew Assembly (`src/askdc/crew/crew.py`)

```python
"""
ASKDCCrew — CrewAI 1.14.3 orchestrator.

@CrewBase automatically loads agents.yaml and tasks.yaml from config/
relative to this file. All agents use NVIDIA NIM via get_crewai_llm().
Crew runs in a thread pool (run_in_executor) to avoid blocking the
async FastAPI event loop.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

import structlog
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

from askdc.crew.tools import (
    get_power_metrics_tool, get_server_detail_tool, get_ticket_detail_tool,
    list_racks_tool, list_servers_tool, list_tickets_tool, search_dc_tool,
)
from askdc.llm.nvidia_nim import get_crewai_llm

log = structlog.get_logger(__name__)
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="crewai")


@CrewBase
class ASKDCCrew:
    agents_config = "config/agents.yaml"
    tasks_config  = "config/tasks.yaml"

    # ── Agents ──────────────────────────────────────────────────────────────

    @agent
    def router_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["router_agent"],
            llm=get_crewai_llm(), verbose=True,
            allow_delegation=True, max_iter=3,
        )

    @agent
    def infra_agent(self) -> Agent:
        """Universal investigator: handles all domains via tool access."""
        return Agent(
            config=self.agents_config["infra_agent"],
            llm=get_crewai_llm(),
            tools=[
                list_servers_tool, get_server_detail_tool, list_racks_tool,
                list_tickets_tool, get_ticket_detail_tool,
                get_power_metrics_tool, search_dc_tool,
            ],
            verbose=True, allow_delegation=False, max_iter=5,
        )

    @agent
    def ticket_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["ticket_agent"],
            llm=get_crewai_llm(),
            tools=[list_tickets_tool, get_ticket_detail_tool, search_dc_tool],
            verbose=True, allow_delegation=False, max_iter=5,
        )

    @agent
    def power_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["power_agent"],
            llm=get_crewai_llm(),
            tools=[get_power_metrics_tool],
            verbose=True, allow_delegation=False, max_iter=3,
        )

    @agent
    def synthesis_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["synthesis_agent"],
            llm=get_crewai_llm(), verbose=True,
            allow_delegation=False, max_iter=3,
        )

    # ── Tasks ────────────────────────────────────────────────────────────────

    @task
    def classify_task(self) -> Task:
        return Task(config=self.tasks_config["classify_task"],
                    agent=self.router_agent())

    @task
    def investigate_task(self) -> Task:
        return Task(config=self.tasks_config["investigate_task"],
                    agent=self.infra_agent(),
                    context=[self.classify_task()])

    @task
    def synthesize_task(self) -> Task:
        return Task(config=self.tasks_config["synthesize_task"],
                    agent=self.synthesis_agent(),
                    context=[self.classify_task(), self.investigate_task()])

    # ── Crew ─────────────────────────────────────────────────────────────────

    @crew
    def crew(self) -> Crew:
        return Crew(agents=self.agents, tasks=self.tasks,
                    process=Process.sequential, verbose=True)

    # ── Async Execution ───────────────────────────────────────────────────────

    def _run_sync(self, question: str, session_context: str) -> str:
        result = self.crew().kickoff(
            inputs={"question": question, "session_context": session_context}
        )
        return str(result)

    async def answer(self, question: str, session_context: str = "") -> str:
        """Run crew asynchronously in thread pool. Timeout: 120s."""
        log.info("crew.start", question=question[:100])
        loop = asyncio.get_running_loop()
        answer = await asyncio.wait_for(
            loop.run_in_executor(_executor, self._run_sync, question, session_context),
            timeout=120.0,
        )
        log.info("crew.complete", answer_length=len(answer))
        return answer

    async def build_enriched_prompt(
        self, question: str, session_context: str = "",
    ) -> str:
        """
        For the SSE endpoint: fetch relevant DC data and build an enriched
        prompt for direct NIM streaming (skips full crew overhead for lower TTFT).
        """
        from askdc.datacenter import get_adapter
        adapter = get_adapter()
        q = question.lower()

        lines = [
            f"Pertanyaan Pengguna: {question}",
            f"Konteks Sesi:\n{session_context}" if session_context
            else "Konteks Sesi: Tidak ada",
        ]
        if any(k in q for k in ("server", "host", "offline", "online", "rack", "rak")):
            servers = adapter.list_servers()
            lines.append(f"Data Server ({len(servers)} total): "
                         f"{[s.model_dump() for s in servers[:20]]}")
        if any(k in q for k in ("ticket", "incident", "tkt", "issue", "sla", "tiket")):
            tickets = adapter.list_tickets()
            lines.append(f"Data Tiket ({len(tickets)} total): "
                         f"{[t.model_dump() for t in tickets[:20]]}")
        if any(k in q for k in ("power", "pue", "cooling", "energy", "ups", "kw", "daya")):
            metrics = adapter.get_power_metrics("datacenter")
            lines.append(f"Metrik Daya: {metrics.model_dump()}")

        return "\n\n".join(lines)
```

### 8.4 CrewAI Tools (`src/askdc/crew/tools.py`)

```python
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
            return json.dumps([
                item.model_dump() if hasattr(item, "model_dump") else item
                for item in obj
            ], default=str)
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
    return _to_json(server) if server else json.dumps({"error": f"Server '{server_id}' tidak ditemukan."})


@tool("Daftar rak di DataCenter")
def list_racks_tool(hall: str = "all") -> str:
    """Daftar rak peralatan. hall: 'all'|'HALL-A'|'HALL-B'."""
    return _to_json(get_adapter().list_racks(hall=hall))


@tool("Daftar tiket dukungan DataCenter")
def list_tickets_tool(status: str = "all", priority: str = "all") -> str:
    """Daftar tiket. status: 'open'|'in_progress'|'closed'|'all'. priority: 'critical'|'high'|'medium'|'low'|'all'.
    Default status='all' matches the adapter interface. Use status='open' explicitly to filter active tickets."""
    return _to_json(get_adapter().list_tickets(status=status, priority=priority))


@tool("Detail tiket berdasarkan ID")
def get_ticket_detail_tool(ticket_id: str) -> str:
    """Detail satu tiket. Format: 'TKT-1042', 'TKT-2001'."""
    ticket = get_adapter().get_ticket(ticket_id)
    return _to_json(ticket) if ticket else json.dumps({"error": f"Tiket '{ticket_id}' tidak ditemukan."})


@tool("Metrik daya dan pendingin DataCenter")
def get_power_metrics_tool(scope: str = "datacenter") -> str:
    """Metrik konsumsi daya. scope: 'datacenter'|'hall-a'|'hall-b'|'RACK-A01'."""
    return _to_json(get_adapter().get_power_metrics(scope=scope))


@tool("Pencarian teks lengkap seluruh data DataCenter")
def search_dc_tool(query: str) -> str:
    """Pencarian teks di semua data DC. Mengembalikan 10 hasil teratas."""
    return _to_json(get_adapter().search(query=query))
```

---

## 9. FastAPI Application

### 9.1 Application Config (`src/askdc/config.py`)

```python
"""
Centralized settings via pydantic-settings BaseSettings.

All values are loaded from environment variables or .env file.
@lru_cache ensures a single Settings instance per process.
"""

from __future__ import annotations
from functools import lru_cache
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8",
        case_sensitive=False, extra="ignore",
    )

    # Application
    app_name: str = "ASKDC"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_reload: bool = False
    app_workers: int = 1
    log_level: str = "INFO"
    log_format: str = "console"

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://askdc:askdc_secret@localhost:5432/askdc"
    )
    db_pool_min_size: int = 5
    db_pool_max_size: int = 20
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600
    db_echo: bool = False

    # NVIDIA NIM
    nvidia_api_key: str = Field(default=...)   # Required — no default
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "meta/llama-3.3-70b-instruct"
    nvidia_max_tokens: int = 2048
    nvidia_temperature: float = 0.2
    nvidia_max_rpm: int = 10
    nvidia_retry_max: int = 3
    nvidia_retry_wait_min: int = 1
    nvidia_retry_wait_max: int = 60

    # DataCenter Adapter
    datacenter_mode: str = "mock"
    dc_api_base_url: str = ""
    dc_api_key: str = ""
    dc_api_timeout: int = 30
    dc_api_max_retries: int = 3

    # Session
    session_ttl_seconds: int = 1800
    session_max_history: int = 20

    # Rate Limiting
    rate_limit_chat: str = "20/minute"
    rate_limit_global: str = "200/minute"

    # CORS
    cors_origins: list[str] = ["http://localhost:8000"]

    @field_validator("app_env")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"app_env must be one of {allowed}")
        return v

    @field_validator("datacenter_mode")
    @classmethod
    def validate_dc_mode(cls, v: str) -> str:
        if v not in {"mock", "real"}:
            raise ValueError("datacenter_mode must be 'mock' or 'real'")
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
```

### 9.2 Rate Limiter Module (`src/askdc/api/limiter.py`)

```python
"""
Centralized rate limiter singleton.

REASON FOR THIS MODULE:
  Without this module, chat.py and stream.py would import `limiter` from main.py,
  creating a circular import chain:
    main.py → api/router.py → api/chat.py → main.py  ← CIRCULAR
  
  Solution: all modules import from api/limiter.py, which has zero deps on main.py.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

from askdc.config import settings

limiter: Limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.rate_limit_global],
)
```

### 9.3 Application Factory (`src/askdc/main.py`)

```python
"""FastAPI application factory and lifespan manager."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from askdc.api.limiter import limiter          # ← from limiter.py, never defined here
from askdc.api.router import api_router
from askdc.config import settings
from askdc.db.engine import engine
from askdc.db.models import Base
from askdc.utils.eviction import run_eviction_loop
from askdc.utils.logging import configure_logging

log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup: configure logging, auto-migrate (dev), start eviction task."""
    configure_logging()
    log.info("askdc.startup", env=settings.app_env,
             dc_mode=settings.datacenter_mode, model=settings.nvidia_model)

    if settings.app_env == "development":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    eviction_task = asyncio.create_task(run_eviction_loop(interval_seconds=300))
    yield

    eviction_task.cancel()
    try:
        await eviction_task
    except asyncio.CancelledError:
        pass
    log.info("askdc.shutdown")
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="ASKDC — DataCenter Intelligence Platform",
        description="Natural language Q&A for DataCenter infrastructure.",
        version="2.0.0",
        docs_url="/api/docs"        if not settings.is_production else None,
        redoc_url="/api/redoc"      if not settings.is_production else None,
        openapi_url="/api/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    app.mount("/static", StaticFiles(directory="static"), name="static")
    app.include_router(api_router)
    return app


app: FastAPI = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "askdc.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_reload and settings.app_env == "development",
        log_level=settings.log_level.lower(),
        workers=1 if settings.app_reload else settings.app_workers,
    )
```

### 9.4 Pydantic Schemas (`src/askdc/schemas/`)

**`chat.py`:**
```python
import uuid
from datetime import datetime, timezone
from enum import StrEnum
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class MessageRole(StrEnum):
    user      = "user"
    assistant = "assistant"
    system    = "system"


class ChatRequest(BaseModel):
    session_id: Optional[uuid.UUID] = None
    message: str = Field(..., min_length=1, max_length=4096)

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        return v.strip()


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    answer: str
    sources_used: list[str] = []
    tokens_used: Optional[int] = None
    response_time_ms: int
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)  # ← timezone-aware
    )


class StreamEvent(BaseModel):
    session_id: uuid.UUID
    delta: str
    done: bool = False
    sources_used: list[str] = []
    error: Optional[str] = None
```

**`datacenter.py`:**
```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class Server(BaseModel):
    id: str
    hostname: str
    ip_address: str
    status: str          # online | offline | maintenance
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
    status: str          # open | in_progress | closed
    priority: str        # critical | high | medium | low
    category: str
    assigned_to: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    sla_due_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    related_asset_id: Optional[str] = None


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
```

### 9.5 FastAPI Dependencies (`src/askdc/dependencies.py`)

```python
"""
FastAPI dependency providers.

get_session_repo() is the primary dependency — it wires an AsyncSession from
the pool into a SessionRepository and injects it into route handlers.
"""

from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from askdc.db.engine import get_db
from askdc.db.repository import SessionRepository


async def get_session_repo(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionRepository:
    """Inject a SessionRepository backed by the request-scoped DB session."""
    return SessionRepository(db)
```

> **Usage in routes:** `repo: Annotated[SessionRepository, Depends(get_session_repo)]`

### 9.6 API Route Summary

> **Note on `StreamEvent` schema:** The `StreamEvent` Pydantic model (defined in `schemas/chat.py`) currently serves as **documentation only** — the SSE endpoint constructs raw `dict` objects instead of using the model directly. In a future refactor, the SSE generator should use `StreamEvent.model_dump()` to guarantee schema consistency between the model definition and the wire format.

| Method | Path | Auth | Rate Limit | Returns |
|--------|------|------|-----------|---------|
| `GET` | `/` | — | Global | HTML (index.html) |
| `POST` | `/chat` | — | 20/min/IP | JSON or HTML fragment |
| `GET` | `/chat/stream` | — | 20/min/IP | `text/event-stream` |
| `GET` | `/health` | — | Global | JSON HealthResponse |
| `GET` | `/metrics` | — | Global | JSON MetricsResponse |
| `GET` | `/api/docs` | — | — | Swagger UI (dev only) |
| `GET` | `/api/redoc` | — | — | ReDoc UI (dev only) |

---

## 10. Frontend

### 10.1 Design Philosophy

| Constraint | Solution |
|-----------|----------|
| Zero JS framework | HTMX 2.0.9 handles all dynamic behavior |
| Zero build step (dev) | TailwindCSS CDN; compiled CSS only for production |
| Client interactions | HyperScript 0.9.14 (declarative, inline `_=` attributes) |
| Server authority | Jinja2 returns HTML fragments, never raw JSON |
| Real-time streaming | `hx-ext="sse"` connects to `/chat/stream` |

### 10.2 TailwindCSS v4 Theme (`static/css/app.css`)

```css
@import "tailwindcss";

@theme {
    --color-primary-500: #3b82f6;
    --color-primary-600: #2563eb;
    --color-primary-700: #1d4ed8;
    --color-dc-green:    #22c55e;
    --color-dc-red:      #ef4444;
    --color-dc-yellow:   #f59e0b;
    --font-mono: "JetBrains Mono", "Fira Code", ui-monospace, monospace;
    --radius-chat: 1.25rem;
}

/* ─── Chat Bubbles ───── */
.bubble-user {
    @apply bg-primary-600 text-white rounded-[var(--radius-chat)] rounded-br-sm;
}
.bubble-assistant {
    @apply bg-white text-gray-900 border border-gray-200
           rounded-[var(--radius-chat)] rounded-bl-sm shadow-sm;
}

/* ─── Streaming cursor blink ──── */
@keyframes cursor-blink {
    0%, 100% { opacity: 1; }
    50%       { opacity: 0; }
}
.streaming-cursor::after {
    content: "▋";
    animation: cursor-blink 0.8s ease-in-out infinite;
    color: var(--color-primary-500);
}

/* ─── Status badges ──── */
.badge-online      { @apply bg-green-100  text-green-800  text-xs font-medium px-2 py-0.5 rounded; }
.badge-offline     { @apply bg-red-100    text-red-800    text-xs font-medium px-2 py-0.5 rounded; }
.badge-maintenance { @apply bg-yellow-100 text-yellow-800 text-xs font-medium px-2 py-0.5 rounded; }
.badge-critical    { @apply bg-red-100    text-red-800    text-xs font-medium px-2 py-0.5 rounded; }
.badge-high        { @apply bg-orange-100 text-orange-800 text-xs font-medium px-2 py-0.5 rounded; }
.badge-medium      { @apply bg-yellow-100 text-yellow-800 text-xs font-medium px-2 py-0.5 rounded; }
.badge-low         { @apply bg-gray-100   text-gray-800   text-xs font-medium px-2 py-0.5 rounded; }

/* ─── Markdown table styling ──── */
.prose table { @apply w-full text-sm border-collapse; }
.prose th    { @apply bg-gray-100 text-left px-3 py-2 font-semibold border border-gray-300; }
.prose td    { @apply px-3 py-2 border border-gray-200; }
.prose tr:nth-child(even) td { @apply bg-gray-50; }
```

> **Production Build:**
> ```bash
> npx @tailwindcss/cli -i ./static/css/app.css -o ./static/css/output.css --minify
> ```
> Then replace the CDN `<script>` in `base.html` with `<link rel="stylesheet" href="/static/css/output.css">`.

### 10.3 Template Overview

| Template | Rendered By | Purpose |
|----------|-------------|---------|
| `base.html` | All pages | Layout, TailwindCSS CDN, HTMX/HyperScript |
| `index.html` | `GET /` | Main chat interface + session persistence JS |
| `partials/message.html` | `POST /chat` (HX-Request) | Full Q&A bubble pair |
| `partials/message_stream.html` | SSE setup | SSE streaming container |
| `partials/error.html` | Any route on error | Error message fragment |

---

## 11. Session Management

### 11.1 Architecture

All session state lives in **PostgreSQL**. There is no Redis, no in-memory dict, no cachetools dependency.

```
New User
  │
  ▼
POST /chat (no session_id)
  │
  ├─ create_session() → INSERT INTO sessions → return Session.id
  ├─ (user message + assistant answer)
  ├─ add_messages() → INSERT INTO messages (x2, bulk)
  └─ Return X-Session-Id header → browser stores in sessionStorage
  
Follow-up Request (session_id present)
  │
  ├─ get_session_with_messages(session_id, last_n=20)
  │     → SELECT sessions + messages (1 query, selectinload)
  ├─ is_expired()? → if True, create new session
  └─ format_context(messages) → plain string, no DB call
```

### 11.2 TTL Eviction (`src/askdc/utils/eviction.py`)

```python
"""Session TTL eviction — background asyncio task."""

from __future__ import annotations
import asyncio
import structlog
from askdc.db.engine import AsyncSessionFactory
from askdc.db.repository import SessionRepository

log = structlog.get_logger(__name__)


async def evict_expired_sessions() -> None:
    """Delete all expired sessions in one bulk SQL DELETE."""
    async with AsyncSessionFactory() as db:
        repo = SessionRepository(db)
        count = await repo.delete_expired_sessions()
        await db.commit()
        log.info("eviction.complete", deleted=count)


async def run_eviction_loop(interval_seconds: int = 300) -> None:
    """Infinite loop: evict expired sessions every `interval_seconds`."""
    while True:
        try:
            await evict_expired_sessions()
        except Exception as exc:
            log.error("eviction.error", error=str(exc))
        await asyncio.sleep(interval_seconds)
```

### 11.3 Context Window Sizing

```
SESSION_MAX_HISTORY = 20 messages
Each message truncated to 500 characters
→ Max context: 20 × 500 = ~10,000 chars ≈ ~2,500 tokens

LLM context limit: 128,000 tokens (llama-3.3-70b)
→ Safe headroom for complex DataCenter responses
```

### 11.4 Session ID Flow (Browser ↔ Server)

```
Browser                           FastAPI
  │                                   │
  │── POST /chat (no session_id) ────►│
  │                                   ├─ create_session()
  │◄── HTML + X-Session-Id header ────┤
  │                                   │
  │   [sessionStorage.setItem]         │
  │                                   │
  │── POST /chat (session_id=UUID) ──►│
  │                                   ├─ get_session_with_messages()
  │◄── HTML fragment ─────────────────┤
```

---

## 12. DataCenter Adapter Layer

### 12.1 Abstract Interface (`src/askdc/datacenter/base.py`)

```python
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
```

### 12.2 Mock Adapter (`src/askdc/datacenter/mock_adapter.py`)

```python
"""Phase 1 MockDataCenterAdapter — serves data from JSON fixture files."""

from __future__ import annotations
import json, re
from datetime import datetime, timezone
from pathlib import Path

from askdc.datacenter.base import DataCenterAdapter
from askdc.schemas.datacenter import PowerMetrics, Rack, SearchResult, Server, Ticket

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Power data is static and doesn't change between requests.
# Hardcoding avoids unnecessary I/O and file management.
_POWER_FIXTURES: dict[str, dict] = {
    "datacenter": {
        "scope": "datacenter", "total_capacity_kw": 2000.0,
        "current_load_kw": 1340.0, "load_percentage": 67.0,
        "pue": 1.38, "cooling_load_kw": 510.0,
        "ups_status": "normal", "carbon_intensity_gco2_kwh": 412.0,
    },
    "hall-a": {
        "scope": "hall-a", "total_capacity_kw": 1000.0,
        "current_load_kw": 680.0, "load_percentage": 68.0,
        "pue": 1.35, "cooling_load_kw": 245.0,
        "ups_status": "normal", "carbon_intensity_gco2_kwh": 412.0,
    },
    "hall-b": {
        "scope": "hall-b", "total_capacity_kw": 1000.0,
        "current_load_kw": 660.0, "load_percentage": 66.0,
        "pue": 1.41, "cooling_load_kw": 265.0,
        "ups_status": "bypass",   # ← UPS in bypass — critical scenario for demos
        "carbon_intensity_gco2_kwh": 412.0,
    },
}


def _load_json(filename: str) -> list[dict]:
    path = FIXTURES_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


class MockDataCenterAdapter(DataCenterAdapter):
    """Loads fixture data once at init. Filtering is done in-memory."""

    def __init__(self) -> None:
        self._servers  = [Server.model_validate(s) for s in _load_json("servers.json")]
        self._racks    = [Rack.model_validate(r)   for r in _load_json("racks.json")]
        self._tickets  = [Ticket.model_validate(t) for t in _load_json("tickets.json")]
        self._servers_by_id = {s.id: s for s in self._servers}
        self._tickets_by_id = {t.id: t for t in self._tickets}

    def list_servers(self, status_filter: str = "all") -> list[Server]:
        return self._servers if status_filter == "all" \
            else [s for s in self._servers if s.status == status_filter]

    def get_server(self, server_id: str) -> Server | None:
        return self._servers_by_id.get(server_id)

    def list_racks(self, hall: str = "all") -> list[Rack]:
        return self._racks if hall == "all" \
            else [r for r in self._racks if r.hall.upper() == hall.upper()]

    def list_tickets(self, status: str = "all", priority: str = "all") -> list[Ticket]:
        result = self._tickets
        if status   != "all": result = [t for t in result if t.status   == status]
        if priority != "all": result = [t for t in result if t.priority == priority]
        return result

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        return self._tickets_by_id.get(ticket_id)

    def get_power_metrics(self, scope: str = "datacenter") -> PowerMetrics:
        data = _POWER_FIXTURES.get(scope.lower(), _POWER_FIXTURES["datacenter"])
        return PowerMetrics(**data, timestamp=datetime.now(timezone.utc))

    def search(self, query: str) -> list[SearchResult]:
        if not query.strip():
            return []
        pat = re.compile(re.escape(query.strip()), re.IGNORECASE)
        results: list[SearchResult] = []

        for s in self._servers:
            if pat.search(f"{s.hostname} {s.workload} {s.owner_team} {s.id}"):
                results.append(SearchResult(
                    type="server", id=s.id, title=s.hostname, relevance_score=0.90,
                    snippet=f"Status: {s.status} | Rak: {s.rack_id} | {s.workload} | Pemilik: {s.owner_team}",
                ))
        for r in self._racks:
            if pat.search(f"{r.id} {r.hall} {r.row}"):
                results.append(SearchResult(
                    type="rack", id=r.id, title=r.id, relevance_score=0.75,
                    snippet=f"Ruang: {r.hall} | {r.used_units}/{r.total_units}U terpakai | {r.current_power_kw:.1f}/{r.max_power_kw}kW",
                ))
        for t in self._tickets:
            if pat.search(f"{t.title} {t.description} {t.id}"):
                results.append(SearchResult(
                    type="ticket", id=t.id, title=t.title, relevance_score=0.85,
                    snippet=f"Status: {t.status} | Prioritas: {t.priority} | Kategori: {t.category}",
                ))

        results.sort(key=lambda r: r.relevance_score, reverse=True)
        return results[:10]
```

### 12.3 Adapter Factory (`src/askdc/datacenter/__init__.py`)

```python
"""Thread-safe singleton factory for DataCenter adapters."""

from __future__ import annotations
import threading
from typing import Optional
from askdc.config import settings
from askdc.datacenter.base import DataCenterAdapter

_adapter: Optional[DataCenterAdapter] = None
_lock = threading.Lock()


def get_adapter() -> DataCenterAdapter:
    """Return the singleton adapter. Thread-safe init via double-checked locking."""
    global _adapter
    if _adapter is None:
        with _lock:
            if _adapter is None:
                if settings.datacenter_mode == "mock":
                    from askdc.datacenter.mock_adapter import MockDataCenterAdapter
                    _adapter = MockDataCenterAdapter()
                else:
                    from askdc.datacenter.real_adapter import RealDataCenterAdapter
                    _adapter = RealDataCenterAdapter()
    return _adapter


def _set_adapter(adapter: Optional[DataCenterAdapter]) -> None:
    """Test helper — inject a custom adapter (pass None to reset)."""
    global _adapter
    _adapter = adapter
```

---

## 13. SSE Streaming

### 13.1 SSE vs WebSocket — Decision Matrix

| Concern | SSE | WebSocket | Winner |
|---------|-----|-----------|--------|
| HTMX native support | ✅ `hx-ext="sse"` | ❌ Requires custom JS | SSE |
| Firewall/proxy friendly | ✅ Standard HTTP/1.1 | ⚠️ Often blocked | SSE |
| Auto-reconnect | ✅ Browser-native | ❌ Manual | SSE |
| Bidirectional | ❌ Server → client only | ✅ Both directions | WebSocket |
| LLM token streaming | ✅ Perfect fit | Overkill | SSE |
| Implementation complexity | ✅ Low | High | SSE |

### 13.2 SSE Endpoint (`src/askdc/api/stream.py`)

```python
"""GET /chat/stream — Server-Sent Events for token streaming."""

from __future__ import annotations
import json, uuid
from collections.abc import AsyncGenerator
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, Request
from sse_starlette.sse import EventSourceResponse

from askdc.api.limiter import limiter
from askdc.config import settings
from askdc.crew.crew import ASKDCCrew
from askdc.db.repository import SessionRepository
from askdc.dependencies import get_session_repo
from askdc.llm.nvidia_nim import nim_chat_complete

router = APIRouter(prefix="/chat", tags=["Chat Stream"])
log    = structlog.get_logger(__name__)

_SYSTEM_PROMPT = (
    "Kamu adalah ASKDC, asisten DataCenter yang cerdas. "
    "Jawab pertanyaan pengguna HANYA menggunakan data DataCenter yang tersedia dalam konteks. "
    "Berikan jawaban yang ringkas, akurat, dan kutip data spesifik. "
    "Gunakan tabel markdown untuk data terstruktur (3+ baris). "
    "Jika informasi tidak ada dalam konteks, nyatakan 'Data tidak tersedia'. "
    "Jangan pernah menebak atau mengarang detail infrastruktur."
)


@router.get("/stream")
@limiter.limit(settings.rate_limit_chat)
async def chat_stream(
    request: Request,
    message: str = Query(..., min_length=1, max_length=4096),
    session_id: str | None = Query(default=None),
    repo: Annotated[SessionRepository, Depends(get_session_repo)] = None,
) -> EventSourceResponse:

    async def event_generator() -> AsyncGenerator[dict, None]:
        resolved_session_id: uuid.UUID | None = None
        full_answer = ""

        try:
            parsed_id: uuid.UUID | None = None
            if session_id:
                try: parsed_id = uuid.UUID(session_id)
                except ValueError: pass

            session = await repo.get_or_create_session(parsed_id)
            resolved_session_id = session.id
            context = SessionRepository.format_context(session.messages)

            enriched_prompt = await ASKDCCrew().build_enriched_prompt(
                question=message, session_context=context,
            )

            stream = await nim_chat_complete(
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user",   "content": enriched_prompt},
                ],
                stream=True,
            )

            async for chunk in stream:
                if await request.is_disconnected():
                    break
                delta = chunk.choices[0].delta.content or ""
                full_answer += delta
                if delta:
                    yield {"event": "token", "data": json.dumps({
                        "session_id": str(resolved_session_id),
                        "delta": delta, "done": False,
                    })}

            if full_answer and resolved_session_id:
                await repo.add_messages(
                    session_id=resolved_session_id,
                    pairs=[("user", message), ("assistant", full_answer)],
                )
                await repo.log_event("stream_complete",
                    session_id=resolved_session_id,
                    payload={"answer_length": len(full_answer)})

            yield {"event": "done", "data": json.dumps({
                "session_id": str(resolved_session_id), "delta": "", "done": True,
            })}

        except Exception as exc:
            log.error("stream.error", error=str(exc))
            yield {"event": "error", "data": json.dumps({
                "session_id": str(resolved_session_id or ""),
                "error": str(exc), "done": True,
            })}

    return EventSourceResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

---

## 14. Prompt Engineering

### 14.1 Classification Prompt Structure

`classify_task` in `tasks.yaml` instructs RouterAgent to output **exactly**:
```
Klasifikasi: <INFRA|TICKETS|POWER|GENERAL>
Keyakinan: <TINGGI|SEDANG|RENDAH>
Alasan: <one sentence in Bahasa Indonesia>
```

This strict output format lets `investigate_task` consume the classification deterministically.

### 14.2 Anti-Hallucination Guard (Synthesis Agent)

The `synthesize_task` in `tasks.yaml` enforces these hard rules:

```
ATURAN KRITIS — WAJIB DIIKUTI:
1. Setiap fakta HARUS berasal dari data investigasi.
2. Jika data tidak ada → tulis "Data tidak tersedia."
3. JANGAN mengarang: nama host, IP, ID tiket, angka daya, ID rak, nama tim.
4. Kutip sumber: "3 server offline _(Sumber: list_servers_tool)_"
5. Gunakan tabel markdown untuk 3+ entitas sejenis.
6. JANGAN menyebut nama agen internal.
```

### 14.3 Context Injection

Session history is injected as a labeled string — never as a raw system message:

```python
# Format produced by SessionRepository.format_context():
"""
User: Berapa banyak server yang sedang offline?
Assistant: Saat ini **1 server** sedang offline: srv-004...
User: Apakah ada tiketnya?
"""
# Injected via: inputs={"session_context": context}
# Available in tasks.yaml as: {session_context}
```

### 14.4 SSE Prompt vs. Full Crew Prompt

| Aspect | REST (`/chat`) | SSE (`/chat/stream`) |
|--------|---------------|----------------------|
| LLM calls | 4 (one per agent) | 1 (direct NIM) |
| Time-to-first-token | ~4–8s | ~1–2s |
| Reasoning quality | High (multi-agent) | Good (enriched prompt) |
| DC data freshness | Full tool calls | Keyword-based adapter calls |
| Best for | Complex analysis | Real-time streaming UX |

---

## 15. Testing Strategy

### 15.1 Test Fixtures (`tests/conftest.py`)

```python
"""Shared pytest fixtures."""

from __future__ import annotations
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest, pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from askdc.datacenter import _set_adapter
from askdc.datacenter.mock_adapter import MockDataCenterAdapter
from askdc.db.engine import get_db
from askdc.db.models import Base
from askdc.db.repository import SessionRepository
from askdc.main import app

TEST_DB_URL = "postgresql+asyncpg://askdc_test:test@localhost:5432/askdc_test"


@pytest.fixture(scope="session")
def test_engine():
    return create_async_engine(TEST_DB_URL, echo=False)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_db(test_engine):
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture
async def db(test_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with factory() as session:
        async with session.begin():
            yield session
            await session.rollback()


@pytest_asyncio.fixture
async def repo(db: AsyncSession) -> SessionRepository:
    return SessionRepository(db)


@pytest.fixture(autouse=True)
def use_mock_dc_adapter():
    """Every test gets a fresh MockDataCenterAdapter. Never hits real DC."""
    _set_adapter(MockDataCenterAdapter())
    yield
    _set_adapter(None)


@pytest.fixture
def mock_crew():
    """Mock the full CrewAI pipeline for fast API tests."""
    with patch("askdc.api.chat.ASKDCCrew") as MockCrew:
        instance = MagicMock()
        instance.answer = AsyncMock(
            return_value="Mock answer: 1 server is offline (srv-004)."
        )
        instance.build_enriched_prompt = AsyncMock(return_value="Mock enriched prompt.")
        MockCrew.return_value = instance
        yield instance


@pytest_asyncio.fixture
async def client(db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
```

### 15.2 Test Data Factories (`tests/factories.py`)

```python
import uuid
from datetime import datetime, timedelta, timezone
import factory
from factory import LazyFunction, Faker
from askdc.db.models import AuditLog, Message, Session


class SessionFactory(factory.Factory):
    class Meta:
        model = Session

    id         = LazyFunction(uuid.uuid4)
    created_at = LazyFunction(lambda: datetime.now(timezone.utc))
    updated_at = LazyFunction(lambda: datetime.now(timezone.utc))
    expires_at = LazyFunction(lambda: datetime.now(timezone.utc) + timedelta(seconds=1800))
    meta       = factory.Dict({"user_agent": "pytest/8.4"})


class MessageFactory(factory.Factory):
    class Meta:
        model = Message

    id         = LazyFunction(uuid.uuid4)
    session_id = LazyFunction(uuid.uuid4)
    role       = factory.Iterator(["user", "assistant"])
    content    = Faker("sentence")
    # NOTE: factory.Maybe("role", ...) was previously used here but is INCORRECT —
    # `role` is a string (always truthy), so tokens_used was always 42 regardless
    # of role. Use a LazyAttribute instead to inspect the role value at build time.
    tokens_used = factory.LazyAttribute(lambda o: 42 if o.role == "assistant" else None)
    created_at = LazyFunction(lambda: datetime.now(timezone.utc))


class AuditLogFactory(factory.Factory):
    class Meta:
        model = AuditLog

    id         = LazyFunction(uuid.uuid4)
    session_id = LazyFunction(uuid.uuid4)
    event_type = factory.Iterator(["chat_request", "stream_complete", "error"])
    payload    = factory.Dict({"response_time_ms": 1234})
    created_at = LazyFunction(lambda: datetime.now(timezone.utc))
```

### 15.3 Coverage Targets

| Module | Target | Priority |
|--------|--------|----------|
| `db/repository.py` | ≥ 95% | 🔴 Critical |
| `datacenter/mock_adapter.py` | ≥ 95% | 🔴 Critical |
| `api/chat.py` | ≥ 90% | 🔴 Critical |
| `db/models.py` | ≥ 90% | 🟡 High |
| `crew/tools.py` | ≥ 85% | 🟡 High |
| `api/stream.py` | ≥ 80% | 🟡 High |
| `llm/nvidia_nim.py` | ≥ 80% | 🟡 High |
| `crew/crew.py` | ≥ 75% | 🟠 Medium |
| **Overall** | **≥ 85%** | |

### 15.4 Test Commands

```bash
# Run all tests
uv run pytest

# Run with coverage HTML report
uv run pytest --cov=src/askdc --cov-report=html
open htmlcov/index.html

# Run only fast unit tests (skip DB integration)
uv run pytest -m "not db" -v

# Run a single file
uv run pytest tests/test_mock_adapter.py -v -s

# Type check
uv run mypy src/askdc

# Lint + format
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

---

## 16. Docker & Deployment

### 16.1 PostgreSQL Init Script (`docker/postgres/init.sql`)

```sql
-- Runs automatically on first container start
CREATE EXTENSION IF NOT EXISTS pgcrypto;          -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pg_stat_statements; -- query analytics

GRANT ALL PRIVILEGES ON DATABASE askdc TO askdc;

-- Production-safe defaults
ALTER DATABASE askdc SET timezone TO 'UTC';
ALTER DATABASE askdc SET statement_timeout TO '30000';              -- 30s
ALTER DATABASE askdc SET idle_in_transaction_session_timeout TO '60000'; -- 1min
```

### 16.2 Dockerfile (Multi-Stage)

```dockerfile
# syntax=docker/dockerfile:1.9
ARG PYTHON_VERSION=3.13

# ─── Base ──────────────────────────────────────────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.11.12 /uv /usr/local/bin/uv
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc curl && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev

COPY src/ src/ templates/ templates/ static/ static/ migrations/ migrations/ alembic.ini ./

# ─── Development ───────────────────────────────────────────────────────────
FROM base AS dev
RUN uv sync --frozen
CMD ["uv", "run", "uvicorn", "askdc.main:app",
     "--host", "0.0.0.0", "--port", "8000", "--reload", "--log-level", "debug"]

# ─── Production ────────────────────────────────────────────────────────────
FROM base AS production

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1

RUN groupadd --gid 1001 askdc && \
    useradd --uid 1001 --gid askdc --shell /bin/bash --create-home askdc
USER askdc
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=15s \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uv", "run", "uvicorn", "askdc.main:app",
     "--host", "0.0.0.0", "--port", "8000",
     "--workers", "4", "--log-level", "info", "--access-log"]
```

### 16.3 Docker Compose (`docker/docker-compose.yml`)

```yaml
services:

  postgres:
    image: postgres:17-alpine
    container_name: askdc-postgres
    environment:
      POSTGRES_USER:     askdc
      POSTGRES_PASSWORD: askdc_secret
      POSTGRES_DB:       askdc
    ports: ["5432:5432"]
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U askdc -d askdc"]
      interval: 10s
      timeout: 5s
      retries: 5
    networks: [askdc-net]
    restart: unless-stopped

  migrate:
    build: { context: .., dockerfile: docker/Dockerfile, target: base }
    container_name: askdc-migrate
    command: ["uv", "run", "alembic", "upgrade", "head"]
    env_file: ../.env
    environment:
      DATABASE_URL: postgresql+asyncpg://askdc:askdc_secret@postgres:5432/askdc
    depends_on:
      postgres: { condition: service_healthy }
    networks: [askdc-net]
    restart: "no"

  askdc:
    build: { context: .., dockerfile: docker/Dockerfile, target: dev }
    container_name: askdc-app
    ports: ["8000:8000"]
    env_file: ../.env
    environment:
      DATABASE_URL: postgresql+asyncpg://askdc:askdc_secret@postgres:5432/askdc
      APP_ENV: development
      APP_RELOAD: "true"
    volumes:
      - ../src:/app/src:ro
      - ../templates:/app/templates:ro
      - ../static:/app/static:ro
    depends_on:
      postgres: { condition: service_healthy }
      migrate:  { condition: service_completed_successfully }
    networks: [askdc-net]
    restart: unless-stopped

volumes:
  postgres_data: { driver: local }

networks:
  askdc-net: { driver: bridge }
```

### 16.4 Local Development (No Docker)

```bash
# Start PostgreSQL only
docker run -d --name askdc-pg \
    -e POSTGRES_USER=askdc -e POSTGRES_PASSWORD=askdc_secret \
    -e POSTGRES_DB=askdc -p 5432:5432 postgres:17-alpine

# Configure
cp .env.example .env   # Edit NVIDIA_API_KEY

# Migrate
uv run alembic upgrade head

# Download frontend assets
curl -o static/js/htmx.min.js         https://unpkg.com/htmx.org@2.0.9/dist/htmx.min.js
curl -o static/js/hyperscript.min.js  https://unpkg.com/hyperscript.org@0.9.14

# Run
uv run uvicorn askdc.main:app --reload --host 0.0.0.0 --port 8000

# Verify
curl http://localhost:8000/health
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Berapa server yang offline?"}'
```

---

## 17. Performance & Scalability

### 17.1 Database Pool Tuning

| Parameter | Dev Default | Production Recommended |
|-----------|-------------|----------------------|
| `DB_POOL_MIN_SIZE` | 5 | 10 |
| `DB_POOL_MAX_SIZE` | 20 | 50 |
| `DB_POOL_TIMEOUT` | 30s | 15s |
| `DB_POOL_RECYCLE` | 3600s | 1800s |
| `pool_pre_ping` | `True` | `True` |

### 17.2 Model Selection Strategy

| Scenario | Model | Reason |
|----------|-------|--------|
| Production Q&A | `meta/llama-3.3-70b-instruct` | Best reasoning, 128k context |
| Development / testing | `meta/llama-3.1-8b-instruct` | 5–10× faster, saves credits |
| Complex reasoning tasks | `deepseek-ai/deepseek-r1` | Superior chain-of-thought |

### 17.3 Latency Breakdown

| Phase | REST `/chat` | SSE `/chat/stream` |
|-------|-------------|-------------------|
| DB + session load | ~5ms | ~5ms |
| DC adapter calls | ~2ms | ~2ms |
| LLM (agent × 4) | 4–8s | — |
| LLM (direct NIM) | — | 1–2s TTFT |
| DB write | ~5ms | ~5ms |
| **Total** | **~4–10s** | **~1–2s TTFT, 4–10s complete** |

### 17.4 Horizontal Scaling

ASKDC is **stateless at the application layer** — all state lives in PostgreSQL. To scale:

```bash
# Scale to 3 app containers (Compose)
docker compose up --scale askdc=3

# Or set workers per container
APP_WORKERS=4  # Recommended: CPU_CORES × 2
```

The `ThreadPoolExecutor` for CrewAI should be tuned to match `APP_WORKERS`:
```python
_executor = ThreadPoolExecutor(
    max_workers=int(os.getenv("APP_WORKERS", 4)),
    thread_name_prefix="crewai"
)
```

---

## 18. Security

### 18.1 API Key Protection

```python
# ✅ CORRECT — mask key in logs
prefix = settings.nvidia_api_key[:8] + "..."
log.info("nim.init", key_prefix=prefix)

# ❌ WRONG — never do this
log.info("nim.init", api_key=settings.nvidia_api_key)
```

### 18.2 Input Validation

- `ChatRequest.message`: stripped, 1–4096 chars, Pydantic v2 validated
- `session_id`: parsed as `uuid.UUID`; invalid UUIDs create new sessions
- `filter_status`, `hall`, `status`, `priority`: enum-validated in tool docstrings

### 18.3 SQL Injection Prevention

- All queries use SQLAlchemy ORM with bound parameters
- No raw SQL in application code (migrations only)
- `text()` expressions in migrations are parameterized

### 18.4 Rate Limiting Architecture

```python
# Two-layer rate limiting:
# Layer 1: slowapi per-IP on /chat and /chat/stream (20/min)
@router.post("")
@limiter.limit(settings.rate_limit_chat)     # "20/minute"
async def chat(request: Request, ...): ...

# Layer 2: CrewAI max_rpm on LLM calls (matches NVIDIA free tier)
"max_rpm": settings.nvidia_max_rpm           # 10 RPM
```

### 18.5 Production Security Checklist

```
Infrastructure
  [ ] APP_ENV=production
  [ ] APP_RELOAD=false
  [ ] DB_ECHO=false
  [ ] Swagger disabled (docs_url=None)
  [ ] CORS_ORIGINS lists only exact production domains
  [ ] DATABASE_URL uses SSL: ?ssl=require
  [ ] Application runs as non-root (uid 1001)
  [ ] PostgreSQL running with encryption-at-rest

Secrets Management
  [ ] NVIDIA_API_KEY in HashiCorp Vault / AWS Secrets Manager
  [ ] DATABASE_URL in secrets manager
  [ ] DC_API_KEY in secrets manager (Phase 2)

Application
  [ ] LOG_FORMAT=json (for log aggregation)
  [ ] Rate limiting at app (slowapi) AND nginx level
  [ ] HEALTHCHECK configured and alerting connected
  [ ] TailwindCSS CDN replaced with compiled output.css
  [ ] uv.lock committed; uv sync --frozen in Dockerfile

Monitoring
  [ ] /health integrated with uptime monitoring
  [ ] /metrics scraped by Prometheus
  [ ] Structured logs shipped to ELK/Datadog/CloudWatch
  [ ] Alert on circuit breaker open (nim.circuit_open log event)
  [ ] Alert on session eviction > 100/batch (potential DB pressure)
```

---

## 19. Phase 2 Migration

### 19.1 What Changes

Only `.env` settings change. All agent logic, routes, schemas, and tests are **identical**.

```dotenv
# Phase 1 → Phase 2: change these two lines
DATACENTER_MODE=real
DC_API_BASE_URL=https://dc-api.internal.company.com
DC_API_KEY=your-real-api-key
```

### 19.2 Real Adapter Stub (`src/askdc/datacenter/real_adapter.py`)

```python
"""Phase 2: RealDataCenterAdapter — connects to the actual DataCenter API."""

from __future__ import annotations
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from askdc.config import settings
from askdc.datacenter.base import DataCenterAdapter
from askdc.schemas.datacenter import PowerMetrics, Rack, SearchResult, Server, Ticket


class RealDataCenterAdapter(DataCenterAdapter):

    def __init__(self) -> None:
        # ⚠️ IMPORTANT: httpx.Client is SYNCHRONOUS. Calling it from an async
        # context (e.g. via run_in_executor) is acceptable for the stub, but
        # the production implementation MUST migrate to httpx.AsyncClient to
        # avoid blocking the event loop. See Phase 2 implementation checklist.
        self._client = httpx.Client(
            base_url=settings.dc_api_base_url,
            headers={
                "Authorization": f"Bearer {settings.dc_api_key}",
                "Content-Type":  "application/json",
                "X-Client":      "ASKDC/2.0",
            },
            timeout=settings.dc_api_timeout,
            verify=True,
        )

    @retry(
        retry=retry_if_exception_type(httpx.HTTPError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        reraise=True,
    )
    def _get(self, path: str, params: dict | None = None) -> dict:
        resp = self._client.get(path, params=params or {})
        resp.raise_for_status()
        return resp.json()

    # ── Implement all 7 methods below ───────────────────────────────────────

    def list_servers(self, status_filter: str = "all") -> list[Server]:
        # TODO: GET /api/v1/servers?status=<status_filter>
        # Map API response fields → Server.model_validate(api_row)
        raise NotImplementedError("Implement with your real DC API.")

    def get_server(self, server_id: str) -> Server | None:
        # TODO: GET /api/v1/servers/{server_id}
        raise NotImplementedError

    def list_racks(self, hall: str = "all") -> list[Rack]:
        # TODO: GET /api/v1/racks?hall=<hall>
        raise NotImplementedError

    def list_tickets(self, status: str = "all", priority: str = "all") -> list[Ticket]:
        # TODO: GET /api/v1/tickets?status=<status>&priority=<priority>
        raise NotImplementedError

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        # TODO: GET /api/v1/tickets/{ticket_id}
        raise NotImplementedError

    def get_power_metrics(self, scope: str = "datacenter") -> PowerMetrics:
        # TODO: GET /api/v1/power?scope=<scope>
        raise NotImplementedError

    def search(self, query: str) -> list[SearchResult]:
        # TODO: GET /api/v1/search?q=<query>
        raise NotImplementedError

    def close(self) -> None:
        self._client.close()
```

### 19.3 Phase 2 Implementation Checklist

```
Core Implementation
  [ ] Implement all 7 methods in RealDataCenterAdapter
  [ ] Map DC API field names → ASKDC schema fields via model_validate()
  [ ] Add async variant (httpx.AsyncClient) if DC API supports concurrency
  [ ] Handle DC API pagination using utils/pagination.py helpers
  [ ] Handle DC API authentication token refresh (if short-lived tokens)

Reliability
  [ ] Add circuit breaker (mirror pattern from nvidia_nim.py)
  [ ] Add response caching: 30s for power metrics, 5min for servers/racks
  [ ] Add retry with exponential backoff for all endpoints
  [ ] Graceful degradation: return cached data if DC API is unreachable

Security
  [ ] Store DC_API_BASE_URL and DC_API_KEY in secrets manager
  [ ] Verify DC API TLS certificate (verify=True, custom CA if needed)
  [ ] Rotate API key without service restart (reload via settings)

Testing
  [ ] Add respx mocks for all DC API endpoints in tests/test_real_adapter.py (new file)
  [ ] Load test adapter under realistic query volume
  [ ] Run full test suite with DATACENTER_MODE=real in staging
  [ ] Validate all 3 SearchResult types return correct data (type: "server" | "rack" | "ticket")
```

---

## 20. Troubleshooting

### 20.1 Application Won't Start

| Error | Cause | Fix |
|-------|-------|-----|
| `ValidationError: nvidia_api_key field required` | Missing env var | `cat .env \| grep NVIDIA_API_KEY`; ensure key starts with `nvapi-` |
| `ModuleNotFoundError: No module named 'askdc'` | Package not installed | `uv sync`; check `packages = ["src/askdc"]` in pyproject.toml |
| `OperationalError: could not connect to server` | PostgreSQL not running | `docker ps \| grep postgres`; check `DATABASE_URL` |
| `FileNotFoundError: Fixture not found` | Missing fixture file | Ensure `fixtures/servers.json`, `racks.json`, `tickets.json` exist; note: `RACK-B04` replaced legacy `RACK-C01` in racks.json |
| `ImportError: cannot import name 'limiter' from 'askdc.main'` | Circular import | Import from `askdc.api.limiter`, not `askdc.main` |

### 20.2 LLM Issues

| Error | Cause | Fix |
|-------|-------|-----|
| `AuthenticationError: Invalid API key` | Wrong key | Verify key starts with `nvapi-` at https://build.nvidia.com |
| `RateLimitError` | Free tier throttled | Switch to `NVIDIA_MODEL=meta/llama-3.1-8b-instruct` |
| `RuntimeError: NIM circuit breaker open` | 5+ consecutive failures | Wait 60s, check NVIDIA NIM status page |
| `asyncio.TimeoutError` | Crew hung > 120s | Check `max_iter` on agents; reduce context size |

### 20.3 CrewAI Issues

| Error | Cause | Fix |
|-------|-------|-----|
| `YAML file not found` | Wrong path in `crew.py` | Verify `agents_config = "config/agents.yaml"` is relative to `crew.py` |
| `KeyError: 'router_agent'` | YAML key mismatch | Check YAML indentation; no trailing spaces |
| `TypeError: 'dict' object is not callable` | `@CrewBase` confusion | Use `self.agents_config["key"]` not `self.agents_config("key")` |
| Crew hangs indefinitely | LLM timeout | `asyncio.wait_for(..., timeout=120.0)` will raise `TimeoutError` |

### 20.4 Database Issues

| Error | Cause | Fix |
|-------|-------|-----|
| `MissingGreenlet` | Lazy-load outside async | Add `selectinload()` to the query |
| `DetachedInstanceError` | Accessing after session close | Set `expire_on_commit=False` in session factory |
| `IntegrityError: duplicate key` | UUID collision (near-impossible) | `gen_random_uuid()` ensures uniqueness |
| `pool_timeout` in production | Pool exhausted | Increase `DB_POOL_MAX_SIZE`; check for uncommitted transactions |

### 20.5 OpenAI SDK v2.x Issues

| Issue | Fix |
|-------|-----|
| `ImportError: cannot import name 'ChatCompletion'` | Use `from openai import AsyncOpenAI` (v2 style) |
| `APIConnectionError` on NIM | Verify `NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1` (no trailing slash) |
| Streaming not working | Ensure `stream=True` and iterate with `async for chunk in stream:` |

---

## 21. Architecture Decision Records

> ADRs document *why* key decisions were made, not just what was decided.

### ADR-001: PostgreSQL for Session Storage (not Redis)

**Date:** 2026-04-01 | **Status:** Accepted

**Context:** Needed a storage backend for chat sessions and conversation history.

**Decision:** Use PostgreSQL 17 (already in the stack) instead of adding Redis.

**Rationale:**
- Eliminates one infrastructure dependency
- Sessions are written once per turn, not frequently enough to justify Redis caching
- `asyncpg` with a connection pool provides sub-5ms reads for session loads
- Full ACID guarantees prevent split-brain session state
- TTL eviction via background asyncio task replaces Redis TTL mechanism

**Consequences:** Maximum session throughput is limited by PG pool size. At ~100 concurrent users, a single PostgreSQL instance handles this comfortably.

---

### ADR-002: InfraAgent as Universal Investigator

**Date:** 2026-04-05 | **Status:** Accepted

**Context:** Three specialist agents (Infra, Ticket, Power) were designed, but routing the investigate_task to the correct one dynamically requires a complex CrewAI Flow.

**Decision:** InfraAgent receives all 7 tools and is always assigned `investigate_task`.

**Rationale:**
- Simplifies the task graph from a dynamic delegation flow to a fixed sequential chain
- InfraAgent uses tool names to infer which domain to investigate
- TicketAgent and PowerAgent are available for Phase 2 Flow-based delegation

**Consequences:** InfraAgent receives all tools regardless of classification. LLM picks the correct tool via its system prompt. Minor token overhead from loading tool descriptions.

---

### ADR-003: SSE over WebSocket for Token Streaming

**Date:** 2026-04-10 | **Status:** Accepted

**Context:** Needed real-time token streaming from NVIDIA NIM to the browser.

**Decision:** Use Server-Sent Events (SSE) via `sse-starlette`.

**Rationale:** HTMX has built-in SSE support (`hx-ext="sse"`), no custom JS required. SSE is unidirectional (server → client), which is exactly the LLM streaming use case. WebSocket would require custom JavaScript and bidirectional overhead.

**Consequences:** Cannot send updates from the browser mid-stream (e.g., cancel). If cancellation is needed in Phase 2, implement via a separate `POST /chat/cancel` REST endpoint.

---

### ADR-004: YAML-First Agent Configuration (Bahasa Indonesia)

**Date:** 2026-04-12 | **Status:** Accepted

**Context:** Agent roles, goals, and backstories could be hardcoded in Python or externalized.

**Decision:** All agent and task definitions are in YAML files (`agents.yaml`, `tasks.yaml`) written in Bahasa Indonesia.

**Rationale:**
- Non-technical stakeholders can read and adjust agent behavior without touching Python
- CrewAI 1.14.3 natively supports `@CrewBase` + YAML path loading
- Bahasa Indonesia aligns with the target operational environment
- YAML changes don't require code review or redeploy (configuration-only change)

**Consequences:** YAML syntax errors cause `KeyError` at startup. Always validate YAML with a linter before deployment.

---

### ADR-005: UV over pip + venv

**Date:** 2026-04-01 | **Status:** Accepted

**Decision:** Use UV as the sole package manager (replacing pip, venv, pyenv).

**Rationale:** UV resolves dependencies 10–100× faster than pip, manages Python versions natively, and produces a `uv.lock` lockfile for reproducible installs in CI/CD.

---

### ADR-006: Separate `api/limiter.py` Module

**Date:** 2026-05-01 | **Status:** Accepted

**Context:** `slowapi` Limiter was initially defined in `main.py`, causing circular imports.

**Decision:** Extract `Limiter` singleton to `src/askdc/api/limiter.py`.

**Rationale:** Breaks the `main.py → router.py → chat.py → main.py` circular import chain. `limiter.py` has zero dependencies on `main.py`.

---

### ADR-007: Power Data Hardcoded in Mock Adapter

**Date:** 2026-04-15 | **Status:** Accepted

**Context:** Server and rack data are loaded from JSON fixtures; power data was proposed as `power.json`.

**Decision:** Power metrics are hardcoded as `_POWER_FIXTURES` dict in `mock_adapter.py`.

**Rationale:** Power readings are static in Phase 1 (nothing changes them between requests). A JSON file adds unnecessary I/O overhead and a file to maintain. Hardcoded values are simpler and equally testable.

---

### ADR-008: format_context() as Pure Function

**Date:** 2026-04-20 | **Status:** Accepted

**Decision:** `SessionRepository.format_context()` is a `@staticmethod` that takes a `list[Message]` and returns a plain string. It makes zero database calls.

**Rationale:** Context formatting is a pure transformation — no side effects, no I/O. Making it a static method with explicit input enforces this contract, makes it trivially testable, and allows calling it outside a repository context.

---

## 22. Operational Runbooks

### 22.1 Runbook: High Error Rate on `/chat`

```
SYMPTOMS  : 5xx responses on /chat, circuit breaker open logs
SEVERITY  : P1 if > 10% of requests; P2 if < 10%

DIAGNOSIS
  1. Check logs: docker logs askdc-app 2>&1 | grep "nim.circuit_open"
  2. Check NVIDIA NIM status: https://status.nvidia.com
  3. Check rate limit: grep "RateLimitError" → switch to 8B model temporarily

MITIGATION
  1. If NIM is down → set NVIDIA_MODEL=meta/llama-3.1-8b-instruct (restart not required)
  2. If circuit open → wait 60s for auto-reset; circuit_open_until is in-memory
  3. If free tier exhausted → switch to a paid NVIDIA NIM tier or wait for monthly reset

RESOLUTION
  - Monitor error rate via /metrics endpoint
  - Set alert: if circuit_failures > 3, page on-call
```

### 22.2 Runbook: PostgreSQL Connection Pool Exhausted

```
SYMPTOMS  : pool_timeout errors, requests hanging
SEVERITY  : P1

DIAGNOSIS
  1. GET /metrics → check db_pool_checkedout vs db_pool_size
  2. Check for long-running queries: SELECT * FROM pg_stat_activity WHERE state = 'idle in transaction';
  3. Check for uncommitted transactions in app logs

MITIGATION
  1. Immediately: increase DB_POOL_MAX_SIZE (rolling restart)
  2. Kill long-running sessions: SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle in transaction' AND query_start < NOW() - INTERVAL '2 minutes';

RESOLUTION
  - Tune DB_POOL_TIMEOUT and DB_POOL_MAX_SIZE in .env
  - Review code for missing await db.commit() patterns
  - Add pg_stat_statements monitoring to Prometheus
```

### 22.3 Runbook: Session TTL Eviction Stuck

```
SYMPTOMS  : sessions table growing without bound, disk pressure
SEVERITY  : P2

DIAGNOSIS
  1. SELECT count(*) FROM sessions WHERE expires_at < NOW(); — should be low
  2. Check eviction logs: grep "eviction.error" in structlog output
  3. Check if asyncio eviction task is running: /health → look for no recent eviction log

MITIGATION
  1. Manual eviction: 
     docker exec -it askdc-app uv run python -c "
     import asyncio
     from askdc.utils.eviction import evict_expired_sessions
     asyncio.run(evict_expired_sessions())
     "
  2. Direct SQL eviction: DELETE FROM sessions WHERE expires_at < NOW();

RESOLUTION  
  - Investigate why asyncio task died (check for unhandled exception in run_eviction_loop)
  - Restart the app to restart the eviction task
```

### 22.4 Runbook: Scaling for High Load

```
TARGET: < 2s REST response time at 100 concurrent users

STEP 1: Vertical (single node)
  - Set APP_WORKERS=4 (one worker per vCPU)
  - Set DB_POOL_MAX_SIZE=50

STEP 2: Horizontal (multiple nodes)
  - docker compose up --scale askdc=3
  - Add nginx upstream with sticky sessions (or stateless round-robin — both work)
  - Ensure all nodes share the same DATABASE_URL

STEP 3: LLM optimization
  - Switch to SSE endpoint for all UX interactions (lower TTFT)
  - Use 8B model for non-critical queries
  - Pre-warm the NIM client via a health-check request on startup

STEP 4: DB optimization
  - Add read replica for session reads (modify get_session_with_messages to use replica)
  - Partition messages table by session_id for very large deployments
```

### 22.5 Runbook: NVIDIA Free Tier Budget Management

```
BUDGET: ~1,000 calls/month on free tier

MONITORING
  - Track nim.circuit_open events (indicates rate exhaustion)
  - Log tokens_used per response to estimate monthly burn

COST REDUCTION
  1. Development: NVIDIA_MODEL=meta/llama-3.1-8b-instruct (faster, uses fewer tokens)
  2. Cache repeated identical queries in Redis (Phase 2 optimization)
  3. Reduce NVIDIA_MAX_TOKENS from 2048 to 1024 for simple queries
  4. Use SSE path (/chat/stream) which makes 1 LLM call vs REST's 4 calls

UPGRADE PATH
  - NVIDIA NIM paid tier: https://build.nvidia.com/pricing
  - Alternative: self-hosted vLLM + Llama weights (Phase 2)
```

---

## 23. Glossary

| Term | Definition |
|------|-----------|
| **ASKDC** | Ask DataCenter — the name of this platform |
| **Adapter Layer** | The `DataCenterAdapter` abstract class and its implementations. Isolates DC-specific logic from the rest of the application. |
| **ASKDCCrew** | The `@CrewBase` class that orchestrates all CrewAI agents and tasks |
| **HTMX** | A library that allows HTML attributes to trigger AJAX requests, SSE connections, and DOM swaps without custom JavaScript |
| **HyperScript** | A scripting language for the browser, written inline in `_=` attributes on HTML elements |
| **N+1 Problem** | A database anti-pattern where loading N items results in N+1 queries (one for the list + one per item). Prevented with `selectinload`. |
| **NIM** | NVIDIA Inference Microservices — hosted LLM API compatible with the OpenAI SDK |
| **Phase 1** | Mock mode: DataCenter is simulated by JSON fixture files |
| **Phase 2** | Real mode: DataCenter is connected via REST/gRPC/SQL APIs |
| **PUE** | Power Usage Effectiveness — ratio of total DC power to IT equipment power. Lower = more efficient. Industry average: 1.58. |
| **Repository Pattern** | Design pattern where all database access goes through a dedicated repository class (`SessionRepository`), never directly in route handlers. |
| **selectinload** | SQLAlchemy eager loading strategy that loads related collections by issuing a separate `SELECT … WHERE id IN (…)` query (NOT a JOIN). Prevents N+1 by batching all parent IDs into a single follow-up query. |
| **SSE** | Server-Sent Events — an HTTP/1.1 mechanism for pushing data from server to browser over a persistent connection. |
| **TTL** | Time-To-Live — the duration a session remains active. Default: 1800s (30 min). |
| **UV** | A Rust-based Python package manager that replaces pip, venv, and pyenv. |
| **YAML-First** | Design philosophy where agent roles, goals, and task descriptions are defined in YAML rather than hardcoded in Python. |

---

## Appendix A — Quick Start

```bash
# ─── 1. Install UV ──────────────────────────────────────────────────────
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.bashrc
uv python install 3.13

# ─── 2. Create Project ──────────────────────────────────────────────────
mkdir askdc && cd askdc
uv init --python 3.13 --name askdc

# ─── 3. Install Dependencies ─────────────────────────────────────────────
uv add fastapi "uvicorn[standard]" "crewai>=1.14.3" "openai>=2.36.0" \
    pydantic "pydantic-settings>=2.14.1" asyncpg \
    "sqlalchemy[asyncio]>=2.0.49" alembic httpx jinja2 \
    sse-starlette slowapi tenacity structlog python-dotenv

uv add --dev pytest pytest-asyncio pytest-cov ruff mypy factory-boy

# ─── 4. Create Directory Structure ───────────────────────────────────────
mkdir -p src/askdc/{api,schemas,db,crew/config,llm,datacenter/fixtures,utils}
mkdir -p templates/partials static/{css,js} migrations/versions tests docker/postgres

# ─── 5. Configure Environment ────────────────────────────────────────────
cp .env.example .env
# → NVIDIA_API_KEY=nvapi-your-key-here

# ─── 6. Start PostgreSQL 17 ──────────────────────────────────────────────
docker run -d --name askdc-pg \
    -e POSTGRES_USER=askdc -e POSTGRES_PASSWORD=askdc_secret \
    -e POSTGRES_DB=askdc -p 5432:5432 postgres:17-alpine

# ─── 7. Run Migrations ───────────────────────────────────────────────────
uv run alembic upgrade head

# ─── 8. Download Frontend Assets ─────────────────────────────────────────
curl -sL -o static/js/htmx.min.js https://unpkg.com/htmx.org@2.0.9/dist/htmx.min.js
curl -sL -o static/js/hyperscript.min.js https://unpkg.com/hyperscript.org@0.9.14

# ─── 9. Start Application ────────────────────────────────────────────────
uv run uvicorn askdc.main:app --reload --host 0.0.0.0 --port 8000

# ─── 10. Verify ──────────────────────────────────────────────────────────
curl http://localhost:8000/health | python3 -m json.tool
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Berapa banyak server yang sedang offline?"}' \
  | python3 -m json.tool

# ─── 11. Open Browser ────────────────────────────────────────────────────
open http://localhost:8000          # Chat interface
open http://localhost:8000/api/docs # Swagger UI (dev only)

# ─── 12. Run Tests ───────────────────────────────────────────────────────
uv run pytest -v
```

---

## Appendix B — Database Schema Reference

```sql
-- ────────────────────────────────────────────────────────────────────────────
-- Prerequisites (run by init.sql or migration 0001)
-- ────────────────────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS pgcrypto;       -- provides gen_random_uuid()

-- ────────────────────────────────────────────────────────────────────────────
-- sessions
-- ────────────────────────────────────────────────────────────────────────────
CREATE TABLE sessions (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at  TIMESTAMPTZ NOT NULL,          -- TTL enforced by eviction task
    meta        JSONB                          -- user_agent, request metadata
);

CREATE INDEX ix_sessions_expires_at ON sessions (expires_at);
-- Used by: eviction bulk DELETE; expire check in get_or_create_session

-- ────────────────────────────────────────────────────────────────────────────
-- messages
-- ────────────────────────────────────────────────────────────────────────────
CREATE TABLE messages (
    id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id   UUID        NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role         VARCHAR(16) NOT NULL,          -- 'user' | 'assistant' | 'system'
    content      TEXT        NOT NULL,
    tokens_used  INTEGER,                       -- populated for assistant only
    sources_used JSONB,                         -- list of tool names used
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_messages_session_id      ON messages (session_id);
CREATE INDEX ix_messages_session_created ON messages (session_id, created_at);
-- Composite index used by: selectinload + ORDER BY created_at

-- ────────────────────────────────────────────────────────────────────────────
-- audit_logs
-- ────────────────────────────────────────────────────────────────────────────
CREATE TABLE audit_logs (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id  UUID        REFERENCES sessions(id) ON DELETE SET NULL,  -- nullable: survives session deletion
    event_type  VARCHAR(64) NOT NULL,   -- 'chat_request'|'stream_complete'|'error'|'eviction'
    payload     JSONB,                  -- event-specific structured data
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_audit_logs_session_id ON audit_logs (session_id);
CREATE INDEX ix_audit_logs_event_type ON audit_logs (event_type);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);
-- created_at index enables time-range queries for observability dashboards
```

---

## Appendix C — JSON Fixture Data

### `fixtures/servers.json` (10 servers, mixed status)

```json
[
  {
    "id": "srv-001", "hostname": "prod-web-01.dc.internal",
    "ip_address": "10.10.1.1", "status": "online",
    "rack_id": "RACK-A01", "rack_unit": 1,
    "cpu_model": "Intel Xeon Gold 6338", "cpu_cores": 32, "ram_gb": 256, "storage_tb": 2.0,
    "os": "Ubuntu 24.04 LTS", "workload": "Kubernetes Node",
    "owner_team": "Platform Engineering", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-002", "hostname": "prod-web-02.dc.internal",
    "ip_address": "10.10.1.2", "status": "online",
    "rack_id": "RACK-A01", "rack_unit": 2,
    "cpu_model": "Intel Xeon Gold 6338", "cpu_cores": 32, "ram_gb": 256, "storage_tb": 2.0,
    "os": "Ubuntu 24.04 LTS", "workload": "Kubernetes Node",
    "owner_team": "Platform Engineering", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-003", "hostname": "prod-db-01.dc.internal",
    "ip_address": "10.10.1.10", "status": "online",
    "rack_id": "RACK-A02", "rack_unit": 1,
    "cpu_model": "AMD EPYC 9354", "cpu_cores": 32, "ram_gb": 512, "storage_tb": 10.0,
    "os": "Rocky Linux 9.3", "workload": "PostgreSQL 17 Primary",
    "owner_team": "Database Team", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-004", "hostname": "dev-app-01.dc.internal",
    "ip_address": "10.10.2.1", "status": "offline",
    "rack_id": "RACK-B04", "rack_unit": 3,
    "cpu_model": "Intel Xeon Silver 4314", "cpu_cores": 16, "ram_gb": 64, "storage_tb": 1.0,
    "os": "Ubuntu 22.04 LTS", "workload": "Dev Environment",
    "owner_team": "Backend Dev", "last_seen": "2026-05-28T14:00:00+00:00"
  },
  {
    "id": "srv-005", "hostname": "prod-cache-01.dc.internal",
    "ip_address": "10.10.1.20", "status": "online",
    "rack_id": "RACK-A03", "rack_unit": 1,
    "cpu_model": "Intel Xeon Gold 6230", "cpu_cores": 20, "ram_gb": 128, "storage_tb": 0.5,
    "os": "Ubuntu 24.04 LTS", "workload": "Redis Cluster",
    "owner_team": "Platform Engineering", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-006", "hostname": "prod-mon-01.dc.internal",
    "ip_address": "10.10.1.30", "status": "online",
    "rack_id": "RACK-B01", "rack_unit": 1,
    "cpu_model": "Intel Xeon Silver 4314", "cpu_cores": 16, "ram_gb": 64, "storage_tb": 5.0,
    "os": "Ubuntu 24.04 LTS", "workload": "Monitoring Stack (Prometheus/Grafana)",
    "owner_team": "SRE Team", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-007", "hostname": "prod-stor-01.dc.internal",
    "ip_address": "10.10.1.40", "status": "maintenance",
    "rack_id": "RACK-B02", "rack_unit": 2,
    "cpu_model": "Intel Xeon Silver 4310", "cpu_cores": 12, "ram_gb": 32, "storage_tb": 100.0,
    "os": "TrueNAS SCALE", "workload": "NFS Storage",
    "owner_team": "Storage Team", "last_seen": "2026-05-29T22:00:00+00:00"
  },
  {
    "id": "srv-008", "hostname": "prod-gpu-01.dc.internal",
    "ip_address": "10.10.1.50", "status": "online",
    "rack_id": "RACK-A04", "rack_unit": 1,
    "cpu_model": "AMD EPYC 9654", "cpu_cores": 96, "ram_gb": 1024, "storage_tb": 4.0,
    "os": "Ubuntu 24.04 LTS", "workload": "AI/ML Training (4x H100)",
    "owner_team": "Data Science", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-009", "hostname": "prod-lb-01.dc.internal",
    "ip_address": "10.10.1.100", "status": "online",
    "rack_id": "RACK-A01", "rack_unit": 42,
    "cpu_model": "Intel Xeon Gold 6230", "cpu_cores": 20, "ram_gb": 64, "storage_tb": 0.5,
    "os": "Ubuntu 24.04 LTS", "workload": "Load Balancer (HAProxy)",
    "owner_team": "Network Team", "last_seen": "2026-05-30T08:00:00+00:00"
  },
  {
    "id": "srv-010", "hostname": "prod-bkp-01.dc.internal",
    "ip_address": "10.10.1.60", "status": "online",
    "rack_id": "RACK-B03", "rack_unit": 1,
    "cpu_model": "Intel Xeon Bronze 3206R", "cpu_cores": 8, "ram_gb": 32, "storage_tb": 50.0,
    "os": "Rocky Linux 9.3", "workload": "Backup Service (Velero/Restic)",
    "owner_team": "SRE Team", "last_seen": "2026-05-30T04:00:00+00:00"
  }
]
```

### `fixtures/racks.json` (8 racks, HALL-A + HALL-B)

```json
[
  {"id": "RACK-A01", "hall": "HALL-A", "row": "ROW-01", "position": 1,
   "total_units": 42, "used_units": 38, "max_power_kw": 20.0, "current_power_kw": 15.2, "server_count": 3},
  {"id": "RACK-A02", "hall": "HALL-A", "row": "ROW-01", "position": 2,
   "total_units": 42, "used_units": 20, "max_power_kw": 20.0, "current_power_kw": 12.4, "server_count": 1},
  {"id": "RACK-A03", "hall": "HALL-A", "row": "ROW-02", "position": 1,
   "total_units": 42, "used_units": 15, "max_power_kw": 15.0, "current_power_kw": 8.1, "server_count": 2},
  {"id": "RACK-A04", "hall": "HALL-A", "row": "ROW-02", "position": 2,
   "total_units": 42, "used_units": 10, "max_power_kw": 40.0, "current_power_kw": 35.6, "server_count": 1},
  {"id": "RACK-B01", "hall": "HALL-B", "row": "ROW-01", "position": 1,
   "total_units": 42, "used_units": 12, "max_power_kw": 15.0, "current_power_kw": 6.8, "server_count": 1},
  {"id": "RACK-B02", "hall": "HALL-B", "row": "ROW-01", "position": 2,
   "total_units": 42, "used_units": 8,  "max_power_kw": 15.0, "current_power_kw": 4.2, "server_count": 1},
  {"id": "RACK-B03", "hall": "HALL-B", "row": "ROW-02", "position": 1,
   "total_units": 42, "used_units": 5,  "max_power_kw": 10.0, "current_power_kw": 3.1, "server_count": 1},
  {"id": "RACK-B04", "hall": "HALL-B", "row": "ROW-02", "position": 2,
   "total_units": 42, "used_units": 18, "max_power_kw": 15.0, "current_power_kw": 9.3, "server_count": 1}
]
```

### `fixtures/tickets.json` (8 tickets, mixed priority/status)

```json
[
  {
    "id": "TKT-0998", "title": "Mati mendadak dev-app-01",
    "description": "Server srv-004 tidak dapat diakses sejak 28 Mei 2026. Dugaan kerusakan catu daya.",
    "status": "open", "priority": "low", "category": "Hardware",
    "assigned_to": null, "created_at": "2026-05-28T14:30:00+00:00",
    "updated_at": "2026-05-28T14:30:00+00:00",
    "sla_due_at": "2026-06-07T23:59:00+00:00",
    "resolution_notes": null, "related_asset_id": "srv-004"
  },
  {
    "id": "TKT-1042", "title": "Pemeliharaan terjadwal RACK-B02 - penggantian drive NFS",
    "description": "Penggantian 4 HDD 16TB pada prod-stor-01. Estimasi downtime 2-3 jam.",
    "status": "in_progress", "priority": "medium", "category": "Pemeliharaan",
    "assigned_to": "Budi Santoso", "created_at": "2026-05-27T09:00:00+00:00",
    "updated_at": "2026-05-29T22:00:00+00:00",
    "sla_due_at": "2026-05-30T06:00:00+00:00",
    "resolution_notes": null, "related_asset_id": "srv-007"
  },
  {
    "id": "TKT-1055", "title": "Peningkatan suhu HALL-A ROW-02 di atas ambang batas",
    "description": "Sensor suhu HALL-A ROW-02 menunjukkan 28°C (batas: 25°C). Kemungkinan filter AC tersumbat.",
    "status": "open", "priority": "high", "category": "Cooling",
    "assigned_to": "Ahmad Fauzi", "created_at": "2026-05-30T06:15:00+00:00",
    "updated_at": "2026-05-30T07:00:00+00:00",
    "sla_due_at": "2026-05-30T12:00:00+00:00",
    "resolution_notes": null, "related_asset_id": "RACK-A04"
  },
  {
    "id": "TKT-1060", "title": "UPS HALL-B dalam mode bypass - baterai perlu diganti",
    "description": "UPS utama HALL-B menunjukkan BYPASS. Baterai melewati batas usia 5 tahun. Server HALL-B tidak terlindungi.",
    "status": "open", "priority": "critical", "category": "Power",
    "assigned_to": "Siti Rahayu", "created_at": "2026-05-30T01:00:00+00:00",
    "updated_at": "2026-05-30T07:30:00+00:00",
    "sla_due_at": "2026-05-30T17:00:00+00:00",
    "resolution_notes": null, "related_asset_id": null
  },
  {
    "id": "TKT-1021", "title": "Permintaan penambahan kapasitas RAM prod-db-01",
    "description": "prod-db-01 mencapai 92% utilisasi RAM saat peak load. Permintaan dari 512GB ke 1TB.",
    "status": "open", "priority": "medium", "category": "Capacity",
    "assigned_to": "Dewi Lestari", "created_at": "2026-05-25T10:00:00+00:00",
    "updated_at": "2026-05-26T15:00:00+00:00",
    "sla_due_at": "2026-06-10T23:59:00+00:00",
    "resolution_notes": null, "related_asset_id": "srv-003"
  },
  {
    "id": "TKT-0987", "title": "Sertifikat SSL prod-web-01 kedaluwarsa",
    "description": "Sertifikat SSL api.company.com kedaluwarsa 15 Juni 2026. Perlu pembaruan segera.",
    "status": "in_progress", "priority": "high", "category": "Security",
    "assigned_to": "Rizki Pratama", "created_at": "2026-05-20T08:00:00+00:00",
    "updated_at": "2026-05-29T11:00:00+00:00",
    "sla_due_at": "2026-06-10T23:59:00+00:00",
    "resolution_notes": null, "related_asset_id": "srv-001"
  },
  {
    "id": "TKT-0950", "title": "Migrasi Kubernetes cluster ke versi 1.30",
    "description": "Upgrade K8s 1.28 → 1.30 pada prod-web-01 dan prod-web-02. Rolling update, zero downtime.",
    "status": "closed", "priority": "medium", "category": "Software",
    "assigned_to": "Platform Engineering", "created_at": "2026-05-10T09:00:00+00:00",
    "updated_at": "2026-05-22T18:00:00+00:00",
    "sla_due_at": "2026-05-25T23:59:00+00:00",
    "resolution_notes": "Upgrade berhasil. Semua node berjalan di versi 1.30.2. Zero downtime.",
    "related_asset_id": null
  },
  {
    "id": "TKT-1001", "title": "Backup gagal pada prod-bkp-01 selama 3 hari",
    "description": "Backup Velero gagal sejak 27 Mei 2026. Timeout ke object storage. Perlu cek network policy.",
    "status": "open", "priority": "high", "category": "Backup",
    "assigned_to": null, "created_at": "2026-05-30T05:00:00+00:00",
    "updated_at": "2026-05-30T05:00:00+00:00",
    "sla_due_at": "2026-05-31T12:00:00+00:00",
    "resolution_notes": null, "related_asset_id": "srv-010"
  }
]
```

---

## Appendix D — Example Conversation Flow

```
═══════════════════════════════════════════════════════════════════════
TURN 1 — Infrastructure Query
───────────────────────────────────────────────────────────────────────
User: "Berapa banyak server yang sedang offline?"

→ RouterAgent   : Klasifikasi: INFRA | Keyakinan: TINGGI
→ InfraAgent    : list_servers_tool(filter_status="offline")
                  Result: [srv-004 | dev-app-01.dc.internal | RACK-C01]
→ SynthesisAgent: Compose formatted answer with source citation

ASKDC:
"Saat ini **1 server** sedang offline:

| ID      | Hostname                | Rak     | Terakhir Dilihat       |
|---------|-------------------------|---------|------------------------|
| srv-004 | dev-app-01.dc.internal  | RACK-B04| 28 Mei 2026, 14:00 UTC |

Workload: **Dev Environment** | Pemilik: Backend Dev
_(Sumber: list_servers_tool)_"

═══════════════════════════════════════════════════════════════════════
TURN 2 — Follow-up (session context used)
───────────────────────────────────────────────────────────────────────
User: "Apakah ada tiket terbuka untuk server itu?"

→ RouterAgent   : Klasifikasi: TICKETS (context: "server itu" = srv-004)
→ InfraAgent    : search_dc_tool(query="dev-app-01")
                  get_ticket_detail_tool(ticket_id="TKT-0998")
→ SynthesisAgent: Compose ticket details

ASKDC:
"Ya, ada **1 tiket terbuka** untuk server tersebut:

**TKT-0998** — Mati mendadak dev-app-01
- **Status:** Terbuka | **Prioritas:** Rendah
- **Ditugaskan:** Belum ditugaskan
- **Batas SLA:** 7 Juni 2026, 23:59 UTC
- **Kategori:** Hardware (dugaan kerusakan catu daya)

_(Sumber: search_dc_tool, get_ticket_detail_tool)_"

═══════════════════════════════════════════════════════════════════════
TURN 3 — Power Query
───────────────────────────────────────────────────────────────────────
User: "Bagaimana status UPS di HALL-B?"

→ RouterAgent   : Klasifikasi: POWER
→ InfraAgent    : get_power_metrics_tool(scope="hall-b")
                  list_tickets_tool(status="open", priority="critical")
→ SynthesisAgent: Compose power + ticket cross-reference

ASKDC:
"⚠️ **UPS HALL-B dalam kondisi BYPASS** — server di HALL-B tidak terlindungi
dari pemadaman mendadak.

| Metrik          | Nilai       |
|-----------------|-------------|
| Status UPS      | ⚠️ BYPASS   |
| PUE             | 1.41        |
| Beban Saat Ini  | 660 kW      |
| Total Kapasitas | 1.000 kW    |
| Utilisasi       | 66%         |

Tiket kritis **TKT-1060** sedang ditangani oleh Siti Rahayu.
SLA: 30 Mei 2026, 17:00 UTC.
_(Sumber: get_power_metrics_tool, list_tickets_tool)_"
═══════════════════════════════════════════════════════════════════════
```

---

## Appendix E — agents.yaml

**Path:** `src/askdc/crew/config/agents.yaml`

```yaml
# =============================================================================
# ASKDC — Konfigurasi Agen CrewAI v1.14.3
# Bahasa: Indonesia  |  Versi: 2.0.0
# =============================================================================

router_agent:
  role: >
    Penyesuai Pertanyaan DataCenter ASKDC
  goal: >
    Mengklasifikasikan pertanyaan pengguna secara akurat ke dalam tepat satu
    kategori: INFRA, TICKETS, POWER, atau GENERAL. Pertimbangkan konteks percakapan
    sebelumnya untuk pertanyaan lanjutan. Nyatakan tingkat keyakinan (TINGGI/SEDANG/RENDAH)
    dan alasan singkat. Jangan pernah menjawab pertanyaan sendiri.
  backstory: >
    Kamu adalah dispatcher cerdas ASKDC dengan ribuan contoh pertanyaan DataCenter.
    Ketepatan klasifikasimu menentukan kualitas jawaban akhir. Tugasmu hanya
    mengklasifikasi — tidak lebih, tidak kurang.

infra_agent:
  role: >
    Spesialis Infrastruktur DataCenter ASKDC
  goal: >
    Menjawab semua pertanyaan tentang server (spesifikasi, status, workload, rak,
    pemilik), rak peralatan (kapasitas, daya, jumlah server), dan aset infrastruktur
    lainnya. Selalu panggil alat untuk data terkini. Tidak pernah mengarang detail.
  backstory: >
    Insinyur infrastruktur senior dengan 15 tahun mengelola DataCenter enterprise.
    Kamu hafal setiap server dan rak. Kamu berbicara dalam fakta yang didukung data.

ticket_agent:
  role: >
    Spesialis Insiden dan Tiket ITSM DataCenter ASKDC
  goal: >
    Menjawab semua pertanyaan tentang tiket dukungan, insiden, status SLA, permintaan
    perubahan, dan jendela pemeliharaan. Data tiket diambil via alat — tidak pernah
    mengarang ID tiket, status, atau penanggung jawab.
  backstory: >
    Pakar ITSM dengan metodologi ITIL v4. Mengelola insiden P1–P4. Secara proaktif
    menyoroti SLA yang mendekati tenggat.

power_agent:
  role: >
    Spesialis Daya dan Pendingin DataCenter ASKDC
  goal: >
    Menjawab semua pertanyaan tentang konsumsi daya, PUE, pendingin, kapasitas energi,
    status UPS, dan intensitas karbon. Selalu ambil metrik terkini sebelum menyebut angka.
  backstory: >
    Pakar manajemen fasilitas dan energi DataCenter. Memantau setiap watt dan BTU.
    Benchmark industri: rata-rata PUE global 1.58. Paham implikasi lingkungan setiap metrik.

synthesis_agent:
  role: >
    Penyusun Jawaban Akhir ASKDC
  goal: >
    Mengambil data investigasi dan menyusunnya menjadi jawaban yang jelas, ringkas,
    dan terformat. Gunakan tabel markdown untuk multi-baris. Kutip sumber setiap fakta.
    Tulis "Data tidak tersedia" jika tidak ada. Jangan menambah informasi yang tidak
    ada dalam laporan investigasi.
  backstory: >
    Penulis teknis senior yang menerjemahkan data infrastruktur kompleks menjadi
    jawaban yang dapat ditindaklanjuti. Kejujuran dan keakuratan adalah nilai tertinggi.
    Tidak pernah menyebut nama agen internal.
```

---

## Appendix F — tasks.yaml

**Path:** `src/askdc/crew/config/tasks.yaml`

```yaml
# =============================================================================
# ASKDC — Konfigurasi Tugas CrewAI v1.14.3
# Bahasa: Indonesia  |  Versi: 2.0.0
# =============================================================================

classify_task:
  description: >
    KONTEKS PERCAKAPAN TERKINI:
    {session_context}

    PERTANYAAN PENGGUNA: {question}

    Klasifikasikan ke tepat satu kategori:
      1. INFRA   — server, rak, perangkat keras, utilisasi, workload, jaringan
      2. TICKETS — tiket ITSM, insiden, SLA, permintaan perubahan
      3. POWER   — energi, PUE, pendingin, kapasitas daya, UPS, emisi karbon
      4. GENERAL — sapaan, pertanyaan kemampuan, di luar cakupan

    Pertimbangkan konteks untuk pertanyaan lanjutan.
    JANGAN menjawab pertanyaan — hanya klasifikasi.

  expected_output: >
    Format WAJIB — persis seperti ini, tidak ada teks lain:

    Klasifikasi: <INFRA|TICKETS|POWER|GENERAL>
    Keyakinan: <TINGGI|SEDANG|RENDAH>
    Alasan: <satu kalimat penjelasan singkat>

investigate_task:
  description: >
    Berdasarkan klasifikasi sebelumnya, lakukan investigasi mendalam untuk:

    PERTANYAAN PENGGUNA: {question}

    ALAT TERSEDIA:
      - list_servers_tool(filter_status)          → daftar server
      - get_server_detail_tool(server_id)         → detail satu server
      - list_racks_tool(hall)                     → daftar rak
      - list_tickets_tool(status, priority)       → daftar tiket
      - get_ticket_detail_tool(ticket_id)         → detail satu tiket
      - get_power_metrics_tool(scope)             → metrik daya
      - search_dc_tool(query)                     → pencarian teks lengkap

    LANGKAH WAJIB:
      1. Pilih alat paling spesifik (contoh: filter 'offline' bukan 'all')
      2. Panggil alat dan catat hasilnya persis seperti dikembalikan
      3. Analisis temuan dan ekstrak poin data relevan
      4. Catat secara eksplisit data yang tidak tersedia

    ATURAN KRITIS:
      - JANGAN menebak atau memperkirakan angka
      - Pertahankan semua nilai PERSIS seperti dari alat
      - Jika tidak ada data: tulis "Tidak ada data ditemukan"

  expected_output: >
    ALAT YANG DIGUNAKAN:
    - [nama_alat](parameter yang digunakan) → ringkasan singkat hasil

    TEMUAN UTAMA:
    - [Poin data kunci dengan nilai persis dari alat]

    KESENJANGAN DATA (jika ada):
    - [Informasi yang diminta tapi tidak tersedia dalam data]

synthesize_task:
  description: >
    Gunakan SEMUA data dari laporan investigasi untuk menjawab:

    PERTANYAAN PENGGUNA: {question}

    ATURAN KRITIS — WAJIB DIIKUTI TANPA PENGECUALIAN:
      1. Setiap fakta HARUS berasal dari data investigasi.
      2. Jika data tidak ada → tulis "Data tidak tersedia."
      3. JANGAN mengarang: nama host, IP, ID tiket, angka daya, ID rak, nama tim.
      4. Kutip sumber untuk setiap fakta: "_(Sumber: nama_alat)_"
      5. Gunakan tabel markdown untuk 3+ entitas sejenis.
      6. Sorot informasi kritis dengan **bold**.
      7. Gunakan Bahasa Indonesia yang natural dan profesional.
      8. JANGAN menyebut nama agen internal (RouterAgent, InfraAgent, dll.).
      9. JANGAN ekspos data JSON mentah kepada pengguna.

  expected_output: >
    Jawaban akhir dalam Bahasa Indonesia, mencakup:
      - Paragraf pembuka berisi jawaban langsung
      - Tabel markdown untuk data terstruktur (3+ item sejenis)
      - Kutipan sumber _(Sumber: nama_alat)_ untuk setiap fakta spesifik
      - "Data tidak tersedia" untuk informasi yang tidak ditemukan
      - Tidak ada nama agen internal atau JSON mentah
```

---

## Appendix G — Changelog

### v2.0.1 (2026-05-29) — Documentation Audit & Corrections

| Category | Fix |
|----------|-----|
| 🔴 Bug | **AuditLog ORM cascade** `cascade="all, delete-orphan"` contradicted SQL `ON DELETE SET NULL`. Changed to `cascade="save-update, merge"` so audit logs survive session deletion via bulk SQL (eviction task). |
| 🔴 Bug | **`MessageFactory.tokens_used`** used `factory.Maybe("role", ...)` with a string field (always truthy → `tokens_used` was always 42). Replaced with `factory.LazyAttribute(lambda o: 42 if o.role == "assistant" else None)`. |
| 🔴 Bug | **`RACK-C01` in `racks.json`** had naming inconsistency (RACK-C in HALL-B). Renamed to `RACK-B04` to match convention. Updated `srv-004.rack_id` accordingly. |
| 🟡 Error | **`selectinload JOIN`** label was technically wrong throughout — `selectinload` issues a separate `SELECT … IN` query, not a SQL JOIN. Corrected in §2.5, §6.4 docstring, and Glossary. |
| 🟡 Error | **§8.2 misplaced** — Rate Limiter docs were inside the CrewAI section. Replaced §8.2 with "Crew Execution Flow & Thread Pool" content; moved Rate Limiter to new §9.2. Renumbered §9.2→9.3, §9.3→9.4, §9.4 split into §9.5 and §9.6. |
| 🟡 Error | **Phase 2 checklist** said "Validate all 7 SearchResult types" — only 3 types exist (`server`, `rack`, `ticket`). The 7 refers to adapter methods, not result types. Fixed. |
| 🟡 Error | **Glossary count** Changelog said "15 terms" but 16 are defined. Corrected to 16. |
| 🟡 Error | **TOC §22 description** said "DB backup" but no DB backup runbook exists. Corrected description to match actual runbooks. |
| 🟠 Gap | **`dependencies.py` undocumented** — listed in directory tree but never explained. Added §9.5 with full code and usage note. |
| 🟠 Gap | **`StreamEvent` not used** — SSE endpoint constructs raw dicts instead of using the Pydantic model. Added §9.6 note with TODO. |
| 🟠 Gap | **`touch_session` never called** — added docstring note explaining it's a forward-compatible hook for a future `POST /session/{id}/renew` endpoint. |
| 🟠 Gap | **`pytest.mark.db` undefined** — `uv run pytest -m "not db"` was documented but the marker was never registered. Added `markers` entry to `[tool.pytest.ini_options]`. |
| 🟠 Gap | **`alembic.ini` credentials** — hardcoded `askdc_secret` with no env-var override path. Added warning comment and override example. |
| 🟠 Gap | **`future=True` deprecated** — `create_async_engine(future=True)` is a no-op in SQLAlchemy 2.0. Added deprecation note. |
| 🟠 Gap | **`RealDataCenterAdapter` sync httpx** — stub uses `httpx.Client` (sync), which would block the event loop in production. Added prominent warning. |
| 🟠 Gap | **`list_tickets_tool` default mismatch** — tool defaulted to `status="open"` while the adapter interface and `MockDataCenterAdapter` default to `status="all"`. Corrected tool default to `"all"` for consistency. |
| 🟠 Gap | **`build_enriched_prompt` missing Indonesian keyword** — "rak" (Indonesian for rack) was absent from the server/rack keyword list, while ticket had "tiket" and power had "daya". Added "rak". |

### v2.0.0 (2026-05-30) — Major Documentation Revision

| Category | Changes |
|----------|---------|
| **Structure** | Added §21 Architecture Decision Records (ADR-001–ADR-008) |
| **Structure** | Added §22 Operational Runbooks (5 runbooks) |
| **Structure** | Added §23 Glossary (16 terms) |
| **Clarity** | Every section now has rationale tables alongside implementation |
| **Clarity** | Added Decision Matrix for SSE vs WebSocket (§13.1) |
| **Clarity** | Added Phase 1 vs Phase 2 comparison table (§1.2) |
| **Clarity** | Added latency breakdown table (§17.3) |
| **Clarity** | Added complete production security checklist (§18.5) |
| **Clarity** | Added Phase 2 implementation checklist (§19.3) |
| **Completeness** | All code includes inline design comments explaining *why* |
| **Completeness** | Troubleshooting expanded to tabular error → cause → fix format |
| **Compact** | Redundant prose replaced with tables; code comments are tighter |

### v1.3.0 (2026-05-28) — Bug Fix Release

| Category | Change |
|----------|--------|
| 🔴 Bug | Circular import: extracted `limiter` to `api/limiter.py` |
| 🔴 Bug | `datetime.utcnow()` → `datetime.now(timezone.utc)` |
| 🔴 Bug | `asyncio.get_event_loop()` → `asyncio.get_running_loop()` |
| 🟡 Gap | Added: `api/limiter.py`, `api/router.py`, `api/pages.py` |
| 🟡 Gap | Added: all 5 Jinja2 templates |
| 🟡 Gap | Added: all 3 JSON fixture files |
| 🟡 Gap | Added: `migrations/env.py`, `0001_initial_schema.py` |
| 🟡 Gap | Added: `docker/postgres/init.sql` |
| 🟡 Gap | Added: `utils/logging.py`, `utils/pagination.py` |
| 🟡 Gap | Added: `tests/factories.py` |
| 🟠 Inconsistency | "DataCenterCrew" → "ASKDCCrew" throughout |
| 🟠 Inconsistency | `power.json` removed from directory tree (hardcoded in mock_adapter) |
| 🟠 Inconsistency | `/metrics` endpoint added to `health.py` |

---

*ASKDC Technical Documentation v2.0.0*
*Last Updated: 2026-05-30 | Platform: ASKDC — DataCenter Intelligence*
*Maintained by: ASKDC Engineering Team*
