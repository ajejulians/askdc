"""POST /chat — REST API endpoint for chat."""

from __future__ import annotations

import time
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates

from askdc.api.limiter import limiter
from askdc.config import settings
from askdc.crew.crew import ASKDCCrew
from askdc.db.repository import SessionRepository
from askdc.dependencies import get_session_repo
from askdc.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["Chat"])
log = structlog.get_logger(__name__)
templates = Jinja2Templates(directory="templates")


@router.post("", response_model=ChatResponse)
@limiter.limit(settings.rate_limit_chat)
async def chat(
    request: Request,
    chat_req: ChatRequest,
    repo: Annotated[SessionRepository, Depends(get_session_repo)],
) -> object:
    start_time = time.time()
    session = await repo.get_or_create_session(chat_req.session_id)
    context = SessionRepository.format_context(session.messages)

    crew_app = ASKDCCrew()
    try:
        answer = await crew_app.answer(chat_req.message, context)

        await repo.add_messages(
            session_id=session.id,
            pairs=[("user", chat_req.message), ("assistant", answer)],
        )

        elapsed_ms = int((time.time() - start_time) * 1000)
        await repo.log_event(
            "chat_request", session_id=session.id, payload={"response_time_ms": elapsed_ms}
        )

        # Check if the request came from HTMX
        if "hx-request" in request.headers:
            return templates.TemplateResponse(
                request,
                "partials/message.html",
                {
                    "user_message": chat_req.message,
                    "assistant_message": answer,
                },
                headers={"X-Session-Id": str(session.id)},
            )

        return ChatResponse(
            session_id=session.id,
            answer=answer,
            response_time_ms=elapsed_ms,
        )

    except Exception as exc:
        log.error("chat.error", error=str(exc))
        await repo.log_event("error", session_id=session.id, payload={"error": str(exc)})
        if "hx-request" in request.headers:
            return templates.TemplateResponse(
                request,
                "partials/error.html",
                {"error": str(exc)},
                status_code=500,
            )
        return JSONResponse({"error": str(exc)}, status_code=500)
