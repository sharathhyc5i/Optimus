"""FastAPI application factory.

``create_app`` wires settings, logging, the database engine, the Redis client,
middleware and routers. Tests call it with overridden settings.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.v1.router import api_router
from app.api.v1.routers import health
from app.core.config import Settings, get_settings
from app.core.db import create_engine, create_session_factory
from app.core.errors import ProblemError, problem_response
from app.core.logging import configure_logging, request_id_ctx
from app.services.embeddings import build_embedder
from app.services.llm_router import LiteLLMRouter, LLMClient

logger = logging.getLogger("app.request")


class AppState:
    """Process-wide resources, stored on ``app.state``."""

    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]
    redis: Redis


def create_app(settings: Settings | None = None, *, llm: LLMClient | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        state = AppState()
        state.engine = engine
        state.session_factory = create_session_factory(engine)
        state.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        app.state.settings = settings
        app.state.db = state
        app.state.llm = llm or LiteLLMRouter(settings, state.redis)
        app.state.embedder = build_embedder(settings)
        app.state.arq = None
        if settings.reflection_mode == "arq":
            app.state.arq = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        logger.info("startup", extra={"app_env": settings.app_env})
        try:
            yield
        finally:
            if app.state.arq is not None:
                await app.state.arq.aclose()
            await state.redis.aclose()
            await engine.dispose()
            logger.info("shutdown")

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=[
            "X-Request-ID",
            "RateLimit-Limit",
            "RateLimit-Remaining",
            "RateLimit-Reset",
        ],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if 0 < len(incoming) <= 64 else uuid.uuid4().hex
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        try:
            length = request.headers.get("content-length", "")
            if length.isdigit() and int(length) > settings.request_body_max_bytes:
                return _problem(413, "payload-too-large", "Request body too large", request_id)
            response: Response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            },
        )
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", extra={"path": request.url.path})
        return _problem(
            500,
            "internal-error",
            "Something went wrong on our side. Please try again.",
            request_id_ctx.get() or "",
        )

    @app.exception_handler(ProblemError)
    async def problem(request: Request, exc: ProblemError) -> JSONResponse:
        return problem_response(request, exc)

    app.include_router(health.router)
    app.include_router(api_router)
    return app


def _problem(status: int, slug: str, title: str, request_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "type": f"https://optimus.app/problems/{slug}",
            "title": title,
            "status": status,
            "request_id": request_id,
        },
        media_type="application/problem+json",
    )
