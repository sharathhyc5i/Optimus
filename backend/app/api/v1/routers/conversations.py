"""Conversation list, detail and delete. Every query is scoped to the caller."""

from __future__ import annotations

import uuid
from datetime import datetime

from app.api.deps import CurrentUserDep, SessionFactoryDep
from app.core.errors import ProblemError
from app.models import Conversation
from app.repositories.chat import ChatRepository
from app.schemas.chat import ConversationDetail, ConversationPage, ConversationSummary, MessageOut
from fastapi import APIRouter, Query, Response

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _summary(c: Conversation) -> ConversationSummary:
    return ConversationSummary(
        id=c.id, title=c.title, mode=c.mode, created_at=c.created_at, updated_at=c.updated_at
    )


@router.get("", response_model=ConversationPage)
async def list_conversations(
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None, description="ISO timestamp from next_cursor"),
) -> ConversationPage:
    before = datetime.fromisoformat(cursor) if cursor else None
    async with session_factory() as session:
        rows = await ChatRepository(session, user.id).list_conversations(limit, before)
        items = [_summary(r) for r in rows]
    next_cursor = items[-1].updated_at.isoformat() if len(items) == limit else None
    return ConversationPage(items=items, next_cursor=next_cursor)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
) -> ConversationDetail:
    async with session_factory() as session:
        repo = ChatRepository(session, user.id)
        conversation = await repo.get_conversation(conversation_id)
        if conversation is None:
            raise ProblemError(404, "not-found", "Conversation not found")
        messages = await repo.messages_for(conversation_id)
        base = _summary(conversation)
        return ConversationDetail(
            **base.model_dump(),
            messages=[
                MessageOut(
                    id=m.id,
                    role=m.role,
                    content=m.content,
                    provider=m.provider,
                    created_at=m.created_at,
                )
                for m in messages
            ],
        )


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
) -> Response:
    async with session_factory() as session:
        deleted = await ChatRepository(session, user.id).delete_conversation(conversation_id)
        await session.commit()
    if not deleted:
        raise ProblemError(404, "not-found", "Conversation not found")
    return Response(status_code=204)
