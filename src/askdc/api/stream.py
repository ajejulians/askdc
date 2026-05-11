"""GET /chat/stream — Server-Sent Events for token streaming."""

from __future__ import annotations

import contextlib
import json
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, Request
from sse_starlette.sse import EventSourceResponse

from askdc.crew.crew import ASKDCCrew
from askdc.db.repository import SessionRepository
from askdc.dependencies import get_session_repo
from askdc.llm.nvidia_nim import nim_chat_complete

router = APIRouter(prefix="/chat", tags=["Chat Stream"])
log = structlog.get_logger(__name__)

_SYSTEM_PROMPT = (
    "Kamu adalah ASKDC, asisten DataCenter yang cerdas. "
    "Jawab pertanyaan pengguna HANYA menggunakan data DataCenter yang tersedia dalam konteks. "
    "Berikan jawaban yang ringkas, akurat, dan kutip data spesifik. "
    "Gunakan tabel markdown untuk data terstruktur (3+ baris). "
    "Jika informasi tidak ada dalam konteks, nyatakan 'Data tidak tersedia'. "
    "Jangan pernah menebak atau mengarang detail infrastruktur."
)


@router.get("/stream")
# @limiter.limit(settings.rate_limit_chat)
async def chat_stream(
    request: Request,
    message: str = Query(..., min_length=1, max_length=4096),
    session_id: str | None = Query(default=None),
    repo: Annotated[SessionRepository | None, Depends(get_session_repo)] = None,
) -> EventSourceResponse:

    async def event_generator() -> AsyncGenerator[dict[str, object]]:
        resolved_session_id: uuid.UUID | None = None
        full_answer = ""

        try:
            parsed_id: uuid.UUID | None = None
            if session_id:
                with contextlib.suppress(ValueError):
                    parsed_id = uuid.UUID(session_id)

            assert repo is not None
            session = await repo.get_or_create_session(parsed_id)
            resolved_session_id = session.id
            context = SessionRepository.format_context(session.messages)

            enriched_prompt = await ASKDCCrew().build_enriched_prompt(
                question=message,
                session_context=context,
            )

            stream = await nim_chat_complete(
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": enriched_prompt},
                ],
                stream=True,
            )

            async for chunk in stream:
                if await request.is_disconnected():
                    break
                delta = chunk.choices[0].delta.content or ""
                full_answer += delta
                if delta:
                    yield {
                        "event": "token",
                        "data": json.dumps(
                            {
                                "session_id": str(resolved_session_id),
                                "delta": delta,
                                "done": False,
                            }
                        ),
                    }

            if full_answer and resolved_session_id:
                await repo.add_messages(
                    session_id=resolved_session_id,
                    pairs=[("user", message), ("assistant", full_answer)],
                )
                await repo.log_event(
                    "stream_complete",
                    session_id=resolved_session_id,
                    payload={"answer_length": len(full_answer)},
                )

            yield {
                "event": "done",
                "data": json.dumps(
                    {
                        "session_id": str(resolved_session_id),
                        "delta": "",
                        "done": True,
                    }
                ),
            }

        except Exception as exc:
            log.error("stream.error", error=str(exc))
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "session_id": str(resolved_session_id or ""),
                        "error": str(exc),
                        "done": True,
                    }
                ),
            }

    return EventSourceResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        ping=15,  # Send a ping every 15s to keep connection alive
    )
