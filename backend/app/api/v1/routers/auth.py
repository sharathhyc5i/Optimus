"""Authentication endpoints.

``POST /auth/dev-session`` issues an anonymous local session. It is only available when
``AUTH_DEV_SESSION_ENABLED=true`` and is refused in production by config validation.
Production sign-in goes through the external provider (Supabase Auth); this backend only
verifies the resulting JWT.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from app.api.deps import CurrentUserDep, SessionFactoryDep, SettingsDep
from app.core.errors import ProblemError
from app.core.security import DEV_TOKEN_TTL, issue_token
from app.repositories.chat import ChatRepository
from app.schemas.chat import DevSessionOut, MeOut
from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/dev-session", response_model=DevSessionOut)
async def create_dev_session(
    settings: SettingsDep, session_factory: SessionFactoryDep
) -> DevSessionOut:
    if not settings.auth_dev_session_enabled:
        raise ProblemError(404, "not-found", "Not found")
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await ChatRepository(session, user_id).ensure_user()
        await session.commit()
    token = issue_token(settings, user_id, ttl=DEV_TOKEN_TTL)
    return DevSessionOut(
        access_token=token,
        expires_in=int(DEV_TOKEN_TTL / timedelta(seconds=1)),
        user_id=user_id,
    )


me_router = APIRouter(tags=["auth"])


@me_router.get("/me", response_model=MeOut)
async def me(user: CurrentUserDep) -> MeOut:
    return MeOut(id=user.id)
