"""Request dependencies: current user, per-user and per-IP rate limits."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from app.core.config import Settings
from app.core.errors import ProblemError
from app.core.rate_limit import check_rate_limit
from app.core.security import InvalidTokenError, decode_token
from app.repositories.chat import ChatRepository
from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.db.session_factory
    return factory


def get_redis(request: Request):  # type: ignore[no-untyped-def]
    return request.app.state.db.redis


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]


def _unauthenticated(detail: str) -> ProblemError:
    return ProblemError(401, "unauthenticated", "Please sign in again.", detail=detail)


async def enforce_ip_limit(request: Request) -> None:
    settings: Settings = request.app.state.settings
    client = request.client.host if request.client else "unknown"
    result = await check_rate_limit(
        request.app.state.db.redis, "ip", client, settings.rate_limit_per_ip_per_minute
    )
    if not result.allowed:
        raise _rate_limited(result.reset_seconds)


def _rate_limited(retry_after: int) -> ProblemError:
    return ProblemError(
        429,
        "rate-limited",
        "Too many requests",
        detail=f"Try again in {retry_after} seconds.",
        headers={"Retry-After": str(retry_after)},
    )


async def get_current_user(
    request: Request,
    session_factory: SessionFactoryDep,
    authorization: Annotated[str | None, Header()] = None,
) -> CurrentUser:
    if not authorization or not authorization.startswith("Bearer "):
        raise _unauthenticated("Missing bearer token.")
    settings: Settings = request.app.state.settings
    try:
        user_id = decode_token(settings, authorization.removeprefix("Bearer ").strip())
    except InvalidTokenError as exc:
        raise _unauthenticated("Invalid or expired token.") from exc
    async with session_factory() as session:
        await ChatRepository(session, user_id).ensure_user()
        await session.commit()
    return CurrentUser(id=user_id)


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


async def enforce_user_limit(
    request: Request,
    user: CurrentUserDep,
) -> None:
    settings: Settings = request.app.state.settings
    result = await check_rate_limit(
        request.app.state.db.redis,
        "user",
        str(user.id),
        settings.rate_limit_per_user_per_minute,
    )
    request.state.rate_limit = result
    if not result.allowed:
        raise _rate_limited(result.reset_seconds)
