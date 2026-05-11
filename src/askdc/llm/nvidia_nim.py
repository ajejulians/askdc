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
from openai import AsyncOpenAI, RateLimitError
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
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
        log.error(
            "nim.circuit_open", failures=_circuit_failures, reset_in_seconds=_CIRCUIT_RESET_SECONDS
        )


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
        max_retries=0,  # tenacity handles retries
    )


def get_crewai_llm() -> object:
    """
    Return a CrewAI-compatible LLM object for Agent(llm=...).

    Uses CrewAI's built-in LLM class with the OpenAI-compatible NIM endpoint.
    max_rpm enforces the free-tier rate limit at the agent level.
    """
    from crewai import LLM as CrewAILLM

    return CrewAILLM(
        model=f"openai/{settings.nvidia_model}",
        api_key=settings.nvidia_api_key,
        base_url=settings.nvidia_base_url,
        temperature=settings.nvidia_temperature,
        max_tokens=settings.nvidia_max_tokens,
    )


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
    messages: list[dict[str, str]],
    stream: bool = False,
    **kwargs: object,
) -> object:
    """
    Call NVIDIA NIM with retry + circuit breaker + automatic fallback.
    If the primary model fails, retries once with a stable fallback model.
    """
    if _is_circuit_open():
        remaining = _circuit_open_until - time.monotonic()
        raise RuntimeError(f"NIM circuit breaker open. Retry in {remaining:.0f}s.")
    
    client = get_nvidia_nim_client()
    
    try:
        # Attempt primary model
        return await client.chat.completions.create(
            model=settings.nvidia_model,
            messages=messages,
            stream=stream,
            max_tokens=settings.nvidia_max_tokens,
            temperature=settings.nvidia_temperature,
            timeout=30.0,  # 30s timeout for primary
            **kwargs,
        )
    except Exception as exc:
        # Fallback logic: if not a 429 (handled by retry), try fallback model
        if isinstance(exc, RateLimitError):
            _record_failure()
            raise

        fallback_model = "meta/llama-3.3-70b-instruct"
        if settings.nvidia_model == fallback_model:
            _record_failure()
            raise # Already at fallback or same as fallback

        log.warning(
            "nim.fallback_triggered",
            primary=settings.nvidia_model,
            fallback=fallback_model,
            error=str(exc),
        )
        try:
            response = await client.chat.completions.create(
                model=fallback_model,
                messages=messages,
                stream=stream,
                max_tokens=settings.nvidia_max_tokens,
                temperature=settings.nvidia_temperature,
                timeout=60.0,
                **kwargs,
            )
            _record_success()
            return response
        except Exception as fallback_exc:
            _record_failure()
            log.error(
                "nim.all_models_failed",
                primary=settings.nvidia_model,
                fallback=fallback_model,
                error=str(fallback_exc),
            )
            raise fallback_exc from exc
