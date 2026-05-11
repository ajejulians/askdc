"""
structlog configuration for ASKDC.

Call configure_logging() once at application startup to set up
structured logging with the following behavior:
  - Development: colorful console output with timestamps
  - Production: JSON-formatted logs for log aggregation systems

Usage in any module:
    import structlog
    log = structlog.get_logger(__name__)
    log.info("module.event", key="value")
"""

from __future__ import annotations

import logging
import sys

import structlog

from askdc.config import settings


def configure_logging() -> None:
    """Configure structlog logging. Call once at application startup."""
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        timestamper,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.dev.set_exc_info,
    ]

    if settings.log_format == "json":
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(
                colors=sys.stderr.isatty(),
                sort_keys=False,
            ),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    root_logger = logging.getLogger()
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(settings.log_level.upper())
    root_logger.addHandler(handler)
    root_logger.setLevel(settings.log_level.upper())
