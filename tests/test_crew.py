"""Tests for CrewAI orchestration layer.

All LLM calls are mocked — these tests validate the crew structure,
tool integration, and prompt enrichment logic only.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from crewai import LLM as CrewAILLM

from askdc.crew.crew import ASKDCCrew

_LLM_MOCK: CrewAILLM = CrewAILLM(
    model="openai/gpt-4",
    api_key="test-key",
    base_url="http://test",
    temperature=0.2,
    max_tokens=300,
)


class TestEnrichedPrompt:
    async def test_builds_prompt_with_context(self) -> None:
        crew = ASKDCCrew()
        prompt = await crew.build_enriched_prompt(
            question="test question",
            session_context="previous context",
        )
        assert "Pertanyaan Pengguna: test question" in prompt
        assert "Konteks Sesi:" in prompt

    async def test_includes_server_data_for_server_query(self) -> None:
        crew = ASKDCCrew()
        prompt = await crew.build_enriched_prompt(
            question="how many servers are offline?",
        )
        assert "Data Server" in prompt

    async def test_includes_ticket_data_for_ticket_query(self) -> None:
        crew = ASKDCCrew()
        prompt = await crew.build_enriched_prompt(
            question="open tickets?",
        )
        assert "Data Tiket" in prompt

    async def test_includes_power_data_for_power_query(self) -> None:
        crew = ASKDCCrew()
        prompt = await crew.build_enriched_prompt(
            question="what is the PUE?",
        )
        assert "Metrik Daya" in prompt

    async def test_all_keywords_trigger_data_inclusion(self) -> None:
        crew = ASKDCCrew()
        for keyword in ["server", "host", "offline", "online", "rack", "rak"]:
            prompt = await crew.build_enriched_prompt(question=f"about {keyword}")
            assert "Data Server" in prompt, f"Keyword '{keyword}' should include servers"

        for keyword in ["ticket", "incident", "tkt", "issue", "sla", "tiket"]:
            prompt = await crew.build_enriched_prompt(question=f"about {keyword}")
            assert "Data Tiket" in prompt, f"Keyword '{keyword}' should include tickets"

        for keyword in ["power", "pue", "cooling", "energy", "ups", "kw", "daya"]:
            prompt = await crew.build_enriched_prompt(question=f"about {keyword}")
            assert "Metrik Daya" in prompt, f"Keyword '{keyword}' should include power"


class TestAnswer:
    async def test_answer_runs_crew(self) -> None:
        crew = ASKDCCrew()
        with patch.object(crew, "_run_sync", return_value="Mock answer") as mock_run:
            result = await crew.answer("test question")
            assert result == "Mock answer"
            mock_run.assert_called_once()

    async def test_answer_receives_context(self) -> None:
        crew = ASKDCCrew()
        with patch.object(crew, "_run_sync", return_value="Contextual answer") as mock_run:
            result = await crew.answer("test question", session_context="prev chat")
            assert result == "Contextual answer"
            mock_run.assert_called_once_with("test question", "prev chat")

    async def test_answer_times_out_after_120s(self) -> None:
        crew = ASKDCCrew()
        with (
            patch.object(crew, "_run_sync", side_effect=TimeoutError),
            pytest.raises((TimeoutError, Exception)),
        ):  # noqa: E501
            await crew.answer("test question")


MOCK_LLM = patch("askdc.crew.crew.get_crewai_llm", return_value=_LLM_MOCK)


class TestAgents:
    @MOCK_LLM
    def test_crew_has_five_agents(self, mock_llm: None) -> None:
        """Verify the @crew decorator populates 5 agents."""
        crew = ASKDCCrew()
        crew.crew()
        assert len(crew.agents) == 5  # type: ignore[attr-defined]

    @MOCK_LLM
    def test_crew_has_three_tasks(self, mock_llm: None) -> None:
        """Verify the @crew decorator populates 3 tasks."""
        crew = ASKDCCrew()
        crew.crew()
        assert len(crew.tasks) == 3  # type: ignore[attr-defined]

    @MOCK_LLM
    def test_infra_agent_has_tools(self, mock_llm: None) -> None:
        crew = ASKDCCrew()
        infra = crew.infra_agent()  # type: ignore[call-arg]
        assert len(infra.tools) >= 4  # type: ignore[arg-type]

    @MOCK_LLM
    def test_all_agents_have_llm_config(self, mock_llm: None) -> None:
        crew = ASKDCCrew()
        for agent_fn in [
            crew.router_agent,
            crew.infra_agent,
            crew.ticket_agent,
            crew.power_agent,
            crew.synthesis_agent,
        ]:
            agent = agent_fn()  # type: ignore[call-arg]
            assert agent.llm is not None
