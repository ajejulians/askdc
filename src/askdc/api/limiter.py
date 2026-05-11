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
