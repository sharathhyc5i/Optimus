"""Chat streaming endpoint (SSE)."""

from __future__ import annotations

import uuid

from app.api.deps import (
    CurrentUser,
    CurrentUserDep,
    SessionFactoryDep,
    SettingsDep,
    enforce_user_limit,
)
from app.core.errors import ProblemError
from app.schemas.chat import ChatStreamRequest
from app.services.chat import TurnRequest, stream_turn
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post(
    "/stream",
    dependencies=[Depends(enforce_user_limit)],
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "SSE event stream"}},
)
async def chat_stream(
    request: Request,
    body: ChatStreamRequest,
    user: CurrentUserDep,
    settings: SettingsDep,
    session_factory: SessionFactoryDep,
) -> StreamingResponse:
    if len(body.message) > settings.chat_max_message_chars:
        raise ProblemError(
            422,
            "message-too-long",
            "Message is too long",
            detail=f"Limit is {settings.chat_max_message_chars} characters.",
        )
    llm = request.app.state.llm
    turn = TurnRequest(
        user_id=_owner(user),
        message=body.message.strip(),
        conversation_id=body.conversation_id,
        mode=body.mode or settings.default_mode,
    )
    stream = stream_turn(
        settings=settings,
        session_factory=session_factory,
        llm=llm,
        request=turn,
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _owner(user: CurrentUser) -> uuid.UUID:
    return user.id
