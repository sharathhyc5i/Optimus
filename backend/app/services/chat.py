"""Runs one chat turn: recall memory, persist the user message, stream the reply, persist it,
then hand the exchange to reflection (worker or inline).

The SSE event contract is unchanged from Phase 2 (see docs/API.md).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from app.api.v1.sse import TurnEvents
from app.brain.persona import build_system_prompt
from app.brain.turn import memory_block, recall, reflect_exchange
from app.core.config import Settings
from app.repositories.chat import ChatRepository
from app.repositories.memory import MemoryRepository
from app.services.embeddings import Embedder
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
    embedder: Embedder,
    request: TurnRequest,
    enqueue_reflection: Callable[[dict[str, str]], Awaitable[None]] | None = None,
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
        user_message = await repo.append_message(conversation, "user", request.message)
        history = await repo.recent_messages(conversation.id, settings.chat_history_turns)
        conversation_id = conversation.id
        user_message_id = user_message.id
        now = datetime.now(UTC)
        memory_session = MemoryRepository(session, request.user_id)
        recalled = await recall(memory_session, embedder, settings, request.message, now)
        await session.commit()

    system_parts = [build_system_prompt(request.mode)]
    block = memory_block(recalled)
    if block is not None:
        system_parts.append(block)
    messages = [
        ChatMessage(role="system", content="\n\n".join(system_parts)),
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

    payload = {
        "user_id": str(request.user_id),
        "conversation_id": str(conversation_id),
        "source_message_id": str(user_message_id),
        "user_text": request.message,
        "assistant_text": reply,
    }
    if enqueue_reflection is not None and settings.reflection_mode == "arq":
        await enqueue_reflection(payload)
    else:
        await reflect_exchange(
            session_factory=session_factory,
            llm=llm,
            embedder=embedder,
            settings=settings,
            user_id=request.user_id,
            conversation_id=conversation_id,
            source_message_id=user_message_id,
            user_text=request.message,
            assistant_text=reply,
        )
