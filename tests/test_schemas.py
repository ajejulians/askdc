"""Tests for Pydantic schema validation."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from askdc.schemas.chat import ChatRequest, ChatResponse, MessageRole, StreamEvent
from askdc.schemas.datacenter import PowerMetrics, SearchResult, Server, Ticket


class TestMessageRole:
    def test_valid_roles(self) -> None:
        assert MessageRole.user.value == "user"
        assert MessageRole.assistant.value == "assistant"
        assert MessageRole.system.value == "system"


class TestChatRequest:
    def test_valid_request(self) -> None:
        req = ChatRequest(message="test message")
        assert req.message == "test message"
        assert req.session_id is None

    def test_valid_request_with_session(self) -> None:
        sid = uuid.uuid4()
        req = ChatRequest(session_id=sid, message="test")
        assert req.session_id == sid

    def test_empty_message_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ChatRequest(message="")

    def test_message_too_long_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ChatRequest(message="x" * 4097)

    def test_message_gets_stripped(self) -> None:
        req = ChatRequest(message="  hello world  ")
        assert req.message == "hello world"

    def test_invalid_session_id_type_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ChatRequest(session_id="not-a-uuid", message="test")


class TestChatResponse:
    def test_valid_response(self) -> None:
        resp = ChatResponse(
            session_id=uuid.uuid4(),
            answer="test answer",
            response_time_ms=150,
        )
        assert resp.answer == "test answer"
        assert resp.response_time_ms == 150

    def test_created_at_defaults_to_utc(self) -> None:
        resp = ChatResponse(
            session_id=uuid.uuid4(),
            answer="test",
            response_time_ms=100,
        )
        assert resp.created_at.tzinfo is not None

    def test_all_fields_optional(self) -> None:
        resp = ChatResponse(
            session_id=uuid.uuid4(),
            answer="test",
            response_time_ms=200,
            sources_used=["tool1"],
            tokens_used=42,
        )
        assert resp.sources_used == ["tool1"]
        assert resp.tokens_used == 42


class TestStreamEvent:
    def test_valid_event(self) -> None:
        event = StreamEvent(session_id=uuid.uuid4(), delta="hello")
        assert event.delta == "hello"
        assert event.done is False

    def test_done_event(self) -> None:
        event = StreamEvent(session_id=uuid.uuid4(), delta="", done=True)
        assert event.done is True

    def test_error_event(self) -> None:
        event = StreamEvent(session_id=uuid.uuid4(), delta="", done=True, error="fail")
        assert event.error == "fail"


class TestServerSchema:
    def test_valid_server(self) -> None:
        server = Server(
            id="srv-001",
            hostname="test",
            ip_address="10.0.0.1",
            status="online",
            rack_id="RACK-01",
            rack_unit=1,
            cpu_model="Xeon",
            cpu_cores=16,
            ram_gb=64,
            storage_tb=2.0,
            os="Linux",
            workload="Web",
            owner_team="Platform",
            last_seen=datetime.now(UTC),
        )
        assert server.id == "srv-001"

    def test_invalid_status_allowed_by_schema(self) -> None:
        server = Server(
            id="srv-001",
            hostname="test",
            ip_address="10.0.0.1",
            status="invalid",
            rack_id="RACK-01",
            rack_unit=1,
            cpu_model="Xeon",
            cpu_cores=16,
            ram_gb=64,
            storage_tb=2.0,
            os="Linux",
            workload="Web",
            owner_team="Platform",
            last_seen=datetime.now(UTC),
        )
        assert server.status == "invalid"


class TestTicketSchema:
    def test_valid_ticket(self) -> None:
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Desc",
            status="open",
            priority="high",
            category="Hardware",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        assert ticket.status == "open"

    def test_ticket_optional_fields(self) -> None:
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Desc",
            status="open",
            priority="medium",
            category="Network",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            assigned_to="Engineer",
            sla_due_at=datetime.now(UTC),
            resolution_notes="Fixed",
            related_asset_id="srv-001",
        )
        assert ticket.assigned_to == "Engineer"


class TestPowerMetrics:
    def test_valid_metrics(self) -> None:
        m = PowerMetrics(
            scope="datacenter",
            total_capacity_kw=1000.0,
            current_load_kw=500.0,
            load_percentage=50.0,
            pue=1.5,
            cooling_load_kw=200.0,
            ups_status="normal",
            carbon_intensity_gco2_kwh=400.0,
            timestamp=datetime.now(UTC),
        )
        assert m.load_percentage == 50.0


class TestSearchResult:
    def test_valid_result(self) -> None:
        r = SearchResult(
            type="server",
            id="srv-001",
            title="web-01",
            snippet="online",
            relevance_score=0.95,
        )
        assert r.relevance_score == 0.95

    def test_score_out_of_range_rejected(self) -> None:
        with pytest.raises(ValidationError):
            SearchResult(
                type="server",
                id="srv-001",
                title="web-01",
                snippet="online",
                relevance_score=1.5,
            )
