"""Data access for users, conversations and messages.

Every method binds ``app.user_id`` for the current transaction before touching
RLS-protected tables. Postgres then enforces ownership even if a filter is missing.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime

from app.models import Conversation, Message, User
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession


class ChatRepository:
    def __init__(self, session: AsyncSession, user_id: uuid.UUID) -> None:
        self._session = session
        self._user_id = user_id

    async def _bind(self) -> None:
        await self._session.execute(
            text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(self._user_id)}
        )

    async def ensure_user(self) -> None:
        # users is an identity table without RLS; it is written by the auth layer only.
        stmt = insert(User).values(id=self._user_id).on_conflict_do_nothing(index_elements=["id"])
        await self._session.execute(stmt)

    async def create_conversation(self, mode: str) -> Conversation:
        await self._bind()
        conversation = Conversation(
            id=uuid.uuid4(), user_id=self._user_id, mode=mode, title="New conversation"
        )
        self._session.add(conversation)
        await self._session.flush()
        return conversation

    async def get_conversation(self, conversation_id: uuid.UUID) -> Conversation | None:
        await self._bind()
        stmt = select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == self._user_id
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_conversations(
        self, limit: int, before: datetime | None = None
    ) -> Sequence[Conversation]:
        await self._bind()
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == self._user_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            .limit(limit)
        )
        if before is not None:
            stmt = stmt.where(Conversation.updated_at < before)
        return (await self._session.execute(stmt)).scalars().all()

    async def delete_conversation(self, conversation_id: uuid.UUID) -> bool:
        await self._bind()
        result = await self._session.execute(
            delete(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == self._user_id
            )
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def append_message(
        self,
        conversation: Conversation,
        role: str,
        content: str,
        provider: str | None = None,
    ) -> Message:
        await self._bind()
        position_stmt = select(func.coalesce(func.max(Message.position), 0)).where(
            Message.conversation_id == conversation.id
        )
        position = int((await self._session.execute(position_stmt)).scalar_one()) + 1
        message = Message(
            id=uuid.uuid4(),
            conversation_id=conversation.id,
            user_id=self._user_id,
            role=role,
            content=content,
            provider=provider,
            position=position,
        )
        self._session.add(message)
        await self._session.execute(
            update(Conversation)
            .where(Conversation.id == conversation.id)
            .values(updated_at=func.now())
        )
        if role == "user" and position == 1:
            title = " ".join(content.split())[:60] or "New conversation"
            await self._session.execute(
                update(Conversation).where(Conversation.id == conversation.id).values(title=title)
            )
        await self._session.flush()
        return message

    async def recent_messages(self, conversation_id: uuid.UUID, limit: int) -> list[Message]:
        await self._bind()
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id, Message.user_id == self._user_id)
            .order_by(Message.position.desc())
            .limit(limit)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        rows.reverse()
        return rows

    async def messages_for(self, conversation_id: uuid.UUID) -> Sequence[Message]:
        await self._bind()
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id, Message.user_id == self._user_id)
            .order_by(Message.position.asc())
        )
        return (await self._session.execute(stmt)).scalars().all()
