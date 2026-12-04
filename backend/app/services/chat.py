"""Runs one chat turn: persist the user message, stream the reply, persist the answer.

Phase 2 uses the LLM router directly. Phase 3 replaces the body with the LangGraph brain
while keeping this event contract.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal

from app.api.v1.sse import TurnEvents
from app.brain.persona import build_system_prompt
from app.core.config import Settings
from app.repositories.chat import ChatRepository
from app.services.llm_router import (
    AllProvidersFailedError,
    ChatMessage,
    LLMClient,
    StreamInterruptedError,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger("app.chat")

FRIENDLY_ERROR = "I couldn't reply just now. Every model provider is busy. Please try again."
INTERRUPTED_ERROR = "The reply was cut off by the model provider. Please try again."


@dataclass(frozen=True)
class TurnRequest:
    user_id: uuid.UUID
    message: str
    conversation_id: uuid.UUID | None
    mode: Literal["friend", "colleague", "assistant"]


async def stream_turn(
    *,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
    llm: LLMClient,
    request: TurnRequest,
) -> AsyncIterator[str]:
    turn = TurnEvents(turn_id=uuid.uuid4().hex)
    yield turn.frame("orb_state", state="thinking")

    async with session_factory() as session:
        repo = ChatRepository(session, request.user_id)
        await repo.ensure_user()
        conversation = None
        if request.conversation_id is not None:
            conversation = await repo.get_conversation(request.conversation_id)
            if conversation is None:
                # Same response as an unknown id; do not reveal whether another user owns it.
                yield turn.frame(
                    "error",
                    code="conversation-not-found",
                    message="That conversation could not be found.",
                    retryable=False,
                )
                return
        if conversation is None:
            conversation = await repo.create_conversation(mode=request.mode)
        await repo.append_message(conversation, "user", request.message)
        history = await repo.recent_messages(conversation.id, settings.chat_history_turns)
        conversation_id = conversation.id
        await session.commit()

    messages = [
        ChatMessage(role="system", content=build_system_prompt(request.mode)),
        *(ChatMessage(role=m.role, content=m.content) for m in history),
    ]

    chunks: list[str] = []
    provider: str | None = None
    try:
        async for token in llm.stream(messages):
            provider = token.provider
            chunks.append(token.text)
            yield turn.frame("token", text=token.text)
    except AllProvidersFailedError:
        logger.warning("turn_failed_all_providers", extra={"conversation_id": str(conversation_id)})
        yield turn.frame("orb_state", state="error")
        yield turn.frame(
            "error", code="all-providers-failed", message=FRIENDLY_ERROR, retryable=True
        )
        return
    except StreamInterruptedError:
        yield turn.frame("orb_state", state="error")
        yield turn.frame(
            "error", code="stream-interrupted", message=INTERRUPTED_ERROR, retryable=True
        )
        return

    reply = "".join(chunks)
    async with session_factory() as session:
        repo = ChatRepository(session, request.user_id)
        conversation = await repo.get_conversation(conversation_id)
        if conversation is None:  # pragma: no cover - deleted mid-turn
            yield turn.frame(
                "error",
                code="conversation-not-found",
                message="Conversation was removed.",
                retryable=False,
            )
            return
        saved = await repo.append_message(conversation, "assistant", reply, provider=provider)
        await session.commit()

    yield turn.frame(
        "done",
        conversation_id=str(conversation_id),
        message_id=str(saved.id),
        provider=provider,
    )
