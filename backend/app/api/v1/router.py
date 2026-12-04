"""Aggregates every v1 router under /api/v1."""

from app.api.deps import enforce_ip_limit
from app.api.v1.routers import auth, chat, conversations, memories
from fastapi import APIRouter, Depends

api_router = APIRouter(prefix="/api/v1", dependencies=[Depends(enforce_ip_limit)])
api_router.include_router(auth.router)
api_router.include_router(auth.me_router)
api_router.include_router(chat.router)
api_router.include_router(conversations.router)
api_router.include_router(memories.router)
api_router.include_router(memories.checkins_router)
