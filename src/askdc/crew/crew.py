"""
ASKDCCrew — CrewAI 1.14.3 orchestrator.

@CrewBase automatically loads agents.yaml and tasks.yaml from config/
relative to this file. All agents use NVIDIA NIM via get_crewai_llm().
Crew runs in a thread pool (run_in_executor) to avoid blocking the
async FastAPI event loop.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import structlog
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

from askdc.crew.tools import (
    get_power_metrics_tool,
    get_server_detail_tool,
    get_ticket_detail_tool,
    list_racks_tool,
    list_servers_tool,
    list_tickets_tool,
    search_dc_tool,
)
from askdc.llm.nvidia_nim import get_crewai_llm

log = structlog.get_logger(__name__)
_executor = ThreadPoolExecutor(
    max_workers=int(os.getenv("APP_WORKERS", 4)), thread_name_prefix="crewai"
)


@CrewBase
class ASKDCCrew:
    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    # ── Agents ──────────────────────────────────────────────────────────────

    @agent
    def router_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["router_agent"],
            llm=get_crewai_llm(),
            verbose=True,
            allow_delegation=True,
            max_iter=3,
        )

    @agent
    def infra_agent(self) -> Agent:
        """Universal investigator: handles all domains via tool access."""
        return Agent(
            config=self.agents_config["infra_agent"],
            llm=get_crewai_llm(),
            tools=[
                list_servers_tool,
                get_server_detail_tool,
                list_racks_tool,
                list_tickets_tool,
                get_ticket_detail_tool,
                get_power_metrics_tool,
                search_dc_tool,
            ],
            verbose=True,
            allow_delegation=False,
            max_iter=5,
        )

    @agent
    def ticket_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["ticket_agent"],
            llm=get_crewai_llm(),
            tools=[list_tickets_tool, get_ticket_detail_tool, search_dc_tool],
            verbose=True,
            allow_delegation=False,
            max_iter=5,
        )

    @agent
    def power_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["power_agent"],
            llm=get_crewai_llm(),
            tools=[get_power_metrics_tool],
            verbose=True,
            allow_delegation=False,
            max_iter=3,
        )

    @agent
    def synthesis_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["synthesis_agent"],
            llm=get_crewai_llm(),
            verbose=True,
            allow_delegation=False,
            max_iter=3,
        )

    # ── Tasks ────────────────────────────────────────────────────────────────

    @task
    def classify_task(self) -> Task:
        return Task(config=self.tasks_config["classify_task"], agent=self.router_agent())

    @task
    def investigate_task(self) -> Task:
        return Task(
            config=self.tasks_config["investigate_task"],
            agent=self.infra_agent(),
            context=[self.classify_task()],
        )

    @task
    def synthesize_task(self) -> Task:
        return Task(
            config=self.tasks_config["synthesize_task"],
            agent=self.synthesis_agent(),
            context=[self.classify_task(), self.investigate_task()],
        )

    # ── Crew ─────────────────────────────────────────────────────────────────

    @crew
    def crew(self) -> Crew:
        return Crew(agents=self.agents, tasks=self.tasks, process=Process.sequential, verbose=True)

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
        self,
        question: str,
        session_context: str = "",
    ) -> str:
        """
        For the SSE endpoint: fetch relevant DC data and build an enriched
        prompt for direct NIM streaming (skips full crew overhead for lower TTFT).
        """
        from askdc.datacenter import get_adapter
        
        adapter = get_adapter()
        q = question.lower()
        loop = asyncio.get_running_loop()

        lines = [
            f"Pertanyaan Pengguna: {question}",
            f"Konteks Sesi:\n{session_context}" if session_context else "Konteks Sesi: Tidak ada",
        ]

        # Resilience: try to fetch data, but don't crash if tools fail
        async def _safe_fetch(tag: str, func: Callable[..., object], *args: object) -> object:  # noqa: ANN401
            try:
                return await loop.run_in_executor(_executor, func, *args)
            except Exception as e:
                log.warning("crew.tool_fetch_error", tag=tag, error=str(e))
                return f"[Error: {tag} data temporarily unavailable]"

        if any(k in q for k in ("server", "host", "offline", "online", "rack", "rak")):
            servers = await _safe_fetch("servers", adapter.list_servers)
            if isinstance(servers, list):
                ser_dump = [s.model_dump() for s in servers[:20]]
                lines.append(f"Data Server ({len(servers)} total): {ser_dump}")
            else:
                lines.append(servers)

        if any(k in q for k in ("ticket", "incident", "tkt", "issue", "sla", "tiket")):
            tickets = await _safe_fetch("tickets", adapter.list_tickets)
            if isinstance(tickets, list):
                tkt_dump = [t.model_dump() for t in tickets[:20]]
                lines.append(f"Data Tiket ({len(tickets)} total): {tkt_dump}")
            else:
                lines.append(tickets)

        if any(k in q for k in ("power", "pue", "cooling", "energy", "ups", "kw", "daya")):
            metrics = await _safe_fetch("power", adapter.get_power_metrics, "datacenter")
            if not isinstance(metrics, str):
                lines.append(f"Metrik Daya: {metrics.model_dump()}")
            else:
                lines.append(metrics)

        return "\n\n".join(lines)
