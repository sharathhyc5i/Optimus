"""ARQ job definitions and the worker settings used by ``arq app.workers.tasks.WorkerSettings``."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any, ClassVar

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.brain.turn import reflect_exchange
from app.core.config import Settings, get_settings
from app.core.db import create_engine, create_session_factory
from app.core.logging import configure_logging
from app.services.embeddings import Embedder, build_embedder
from app.services.llm_router import LiteLLMRouter, LLMClient


async def reflect_turn(ctx: dict[str, Any], payload: dict[str, str]) -> int:
    """Run reflection for one finished exchange. Returns the number of memories written."""
    deps: _Deps = ctx["deps"]
    saved = await reflect_exchange(
        session_factory=deps.session_factory,
        llm=deps.llm,
        embedder=deps.embedder,
        settings=deps.settings,
        user_id=uuid.UUID(payload["user_id"]),
        conversation_id=uuid.UUID(payload["conversation_id"]),
        source_message_id=uuid.UUID(payload["source_message_id"]),
        user_text=payload["user_text"],
        assistant_text=payload["assistant_text"],
    )
    return len(saved)


class _Deps:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        llm: LLMClient,
        embedder: Embedder,
    ) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.llm = llm
        self.embedder = embedder


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    ctx["engine"] = engine
    ctx["redis"] = redis
    ctx["deps"] = _Deps(
        settings=settings,
        session_factory=create_session_factory(engine),
        llm=LiteLLMRouter(settings, redis),
        embedder=build_embedder(settings),
    )


async def shutdown(ctx: dict[str, Any]) -> None:
    await ctx["redis"].aclose()
    await ctx["engine"].dispose()


class WorkerSettings:
    functions: ClassVar[list[Callable[..., Any]]] = [reflect_turn]
    on_startup = startup
    on_shutdown = shutdown
    max_tries = 3
    job_timeout = 120
