import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class MessageRole(StrEnum):
    user = "user"
    assistant = "assistant"
    system = "system"


class ChatRequest(BaseModel):
    session_id: uuid.UUID | None = None
    message: str = Field(..., min_length=1, max_length=4096)

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        return v.strip()


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    answer: str
    sources_used: list[str] = []
    tokens_used: int | None = None
    response_time_ms: int
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)  # ← timezone-aware
    )


class StreamEvent(BaseModel):
    session_id: uuid.UUID
    delta: str
    done: bool = False
    sources_used: list[str] = []
    error: str | None = None
