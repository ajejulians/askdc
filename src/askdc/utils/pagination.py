"""
Pagination utilities for DataCenter API responses.

Handles both offset-based and simple cursor-based logic.
"""

from __future__ import annotations

from pydantic import BaseModel


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    size: int
    has_next: bool
    next_cursor: str | None = None


def paginate_list[T](items: list[T], page: int = 1, size: int = 20) -> PaginatedResponse[T]:
    """Simple offset-based pagination for in-memory lists."""
    start = (page - 1) * size
    end = start + size
    total = len(items)

    return PaginatedResponse(
        items=items[start:end],
        total=total,
        page=page,
        size=size,
        has_next=end < total,
    )
