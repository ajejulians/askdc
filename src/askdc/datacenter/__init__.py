"""Thread-safe singleton factory for DataCenter adapters."""

from __future__ import annotations

import threading

from askdc.config import settings
from askdc.datacenter.base import DataCenterAdapter

_adapter: DataCenterAdapter | None = None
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


def _set_adapter(adapter: DataCenterAdapter | None) -> None:
    """Test helper — inject a custom adapter (pass None to reset)."""
    global _adapter
    _adapter = adapter
