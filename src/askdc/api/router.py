"""Central router registry."""

from fastapi import APIRouter

from askdc.api import chat, health, pages, stream

api_router = APIRouter()

api_router.include_router(pages.router)
api_router.include_router(health.router)
api_router.include_router(chat.router)
api_router.include_router(stream.router)
