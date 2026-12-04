"""Data access for memories and check-ins. Every method binds ``app.user_id`` first (RLS)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.models.memory import CheckIn, Memory
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class Candidate:
    memory: Memory
    similarity: float
    keyword_rank: float


class MemoryRepository:
    def __init__(self, session: AsyncSession, user_id: uuid.UUID) -> None:
        self._session = session
        self._user_id = user_id

    async def _bind(self) -> None:
        await self._session.execute(
            text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(self._user_id)}
        )

    async def insert(
        self,
        kind: str,
        content: str,
        vector: list[float],
        *,
        importance: int,
        confidence: float,
        source_message_id: uuid.UUID | None,
        conversation_id: uuid.UUID | None,
        now: datetime,
    ) -> Memory:
        await self._bind()
        memory = Memory(
            id=uuid.uuid4(),
            user_id=self._user_id,
            type=kind,
            content=content,
            embedding=vector,
            importance=importance,
            confidence=confidence,
            source_message_id=source_message_id,
            conversation_id=conversation_id,
            created_at=now,
            last_accessed_at=now,
            last_confirmed_at=now,
        )
        self._session.add(memory)
        await self._session.flush()
        return memory

    async def nearest(self, kind: str, vector: list[float], k: int) -> list[tuple[Memory, float]]:
        """Closest live memories of one type, with cosine similarity in [-1, 1]."""
        await self._bind()
        distance = Memory.embedding.cosine_distance(vector)
        stmt = (
            select(Memory, distance)
            .where(
                Memory.user_id == self._user_id,
                Memory.type == kind,
                Memory.deleted_at.is_(None),
                Memory.superseded_by.is_(None),
            )
            .order_by(distance)
            .limit(k)
        )
        rows = (await self._session.execute(stmt)).all()
        return [(row[0], 1.0 - float(row[1])) for row in rows]

    async def retrieve(
        self, query_text: str, vector: list[float], limit: int, *, kinds: tuple[str, ...]
    ) -> list[Candidate]:
        """Hybrid candidate set: top vector matches plus top keyword matches, merged by id."""
        await self._bind()
        live = [
            Memory.user_id == self._user_id,
            Memory.type.in_(kinds),
            Memory.deleted_at.is_(None),
            Memory.superseded_by.is_(None),
        ]
        distance = Memory.embedding.cosine_distance(vector)
        vector_rows = (
            await self._session.execute(
                select(Memory, distance).where(*live).order_by(distance).limit(limit)
            )
        ).all()
        keyword_rows: list[tuple[Memory, float]] = []
        if has_searchable_text(query_text):
            match = func.websearch_to_tsquery("simple", query_text)
            rank = func.ts_rank(Memory.content_tsv, match)
            result = await self._session.execute(
                select(Memory, rank.label("rank"))
                .where(*live, Memory.content_tsv.op("@@")(match))
                .order_by(rank.desc())
                .limit(limit)
            )
            keyword_rows = [(row[0], float(row[1])) for row in result.all()]
        merged: dict[uuid.UUID, Candidate] = {}
        for memory, dist in vector_rows:
            merged[memory.id] = Candidate(memory, 1.0 - float(dist), 0.0)
        for memory, kw_rank in keyword_rows:
            existing = merged.get(memory.id)
            similarity = existing.similarity if existing is not None else 0.0
            merged[memory.id] = Candidate(memory, similarity, kw_rank)
        return list(merged.values())

    async def touch(self, memory_ids: list[uuid.UUID], now: datetime) -> None:
        if not memory_ids:
            return
        await self._bind()
        await self._session.execute(
            update(Memory)
            .where(Memory.id.in_(memory_ids), Memory.user_id == self._user_id)
            .values(last_accessed_at=now)
        )

    async def confirm(self, memory: Memory, *, now: datetime) -> None:
        await self._bind()
        await self._session.execute(
            update(Memory)
            .where(Memory.id == memory.id, Memory.user_id == self._user_id)
            .values(last_confirmed_at=now, confidence=text("LEAST(1.0, confidence + 0.1)"))
        )

    async def mark_superseded(self, old: Memory, new_id: uuid.UUID) -> None:
        await self._bind()
        await self._session.execute(
            update(Memory)
            .where(Memory.id == old.id, Memory.user_id == self._user_id)
            .values(superseded_by=new_id)
        )

    async def get(self, memory_id: uuid.UUID) -> Memory | None:
        await self._bind()
        stmt = select(Memory).where(
            Memory.id == memory_id, Memory.user_id == self._user_id, Memory.deleted_at.is_(None)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_memories(
        self, *, kind: str | None, pinned: bool | None, limit: int, offset: int
    ) -> list[Memory]:
        await self._bind()
        stmt = select(Memory).where(
            Memory.user_id == self._user_id,
            Memory.deleted_at.is_(None),
            Memory.superseded_by.is_(None),
        )
        if kind is not None:
            stmt = stmt.where(Memory.type == kind)
        if pinned is not None:
            stmt = stmt.where(Memory.pinned.is_(pinned))
        stmt = stmt.order_by(Memory.created_at.desc(), Memory.id.desc()).limit(limit).offset(offset)
        return list((await self._session.execute(stmt)).scalars().all())

    async def soft_delete(self, memory: Memory, now: datetime) -> None:
        await self._bind()
        await self._session.execute(
            update(Memory)
            .where(Memory.id == memory.id, Memory.user_id == self._user_id)
            .values(deleted_at=now)
        )

    async def wipe(self, now: datetime) -> int:
        await self._bind()
        result = await self._session.execute(
            update(Memory)
            .where(Memory.user_id == self._user_id, Memory.deleted_at.is_(None))
            .values(deleted_at=now)
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]

    async def add_checkin(
        self, *, prompt: str, due_at: datetime, source_memory_id: uuid.UUID | None, now: datetime
    ) -> CheckIn:
        await self._bind()
        checkin = CheckIn(
            id=uuid.uuid4(),
            user_id=self._user_id,
            due_at=due_at,
            prompt=prompt,
            source_memory_id=source_memory_id,
            status="pending",
            created_at=now,
        )
        self._session.add(checkin)
        await self._session.flush()
        return checkin

    async def due_checkins(self, now: datetime, limit: int) -> list[CheckIn]:
        await self._bind()
        stmt = (
            select(CheckIn)
            .where(
                CheckIn.user_id == self._user_id, CheckIn.status == "pending", CheckIn.due_at <= now
            )
            .order_by(CheckIn.due_at)
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def set_checkin_status(self, checkin_id: uuid.UUID, status: str) -> CheckIn | None:
        await self._bind()
        checkin = (
            await self._session.execute(
                select(CheckIn).where(CheckIn.id == checkin_id, CheckIn.user_id == self._user_id)
            )
        ).scalar_one_or_none()
        if checkin is not None:
            checkin.status = status
            await self._session.flush()
        return checkin


def has_searchable_text(query: str) -> bool:
    return any(ch.isalnum() for ch in query)
