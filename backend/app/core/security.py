"""JWT issuing and verification.

Tokens are HS256 and Supabase-compatible (``sub``, ``aud``, ``exp``). The signing
secret is ``AUTH_SECRET``: set it to the Supabase JWT secret in deployment, or
use the dev session endpoint locally.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import Settings

ALGORITHM = "HS256"
DEV_TOKEN_TTL = timedelta(hours=12)


class InvalidTokenError(Exception):
    """Raised for any token that is malformed, expired, unsigned or for the wrong audience."""


def issue_token(settings: Settings, user_id: uuid.UUID, ttl: timedelta = DEV_TOKEN_TTL) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "aud": settings.auth_jwt_audience,
        "iat": now,
        "exp": now + ttl,
        "role": "authenticated",
    }
    return jwt.encode(payload, settings.auth_secret.get_secret_value(), algorithm=ALGORITHM)


def decode_token(settings: Settings, token: str) -> uuid.UUID:
    try:
        claims = jwt.decode(
            token,
            settings.auth_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            audience=settings.auth_jwt_audience,
            options={"require": ["exp", "sub", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("invalid token") from exc
    try:
        return uuid.UUID(str(claims["sub"]))
    except ValueError as exc:
        raise InvalidTokenError("subject is not a user id") from exc
