"""Memory and check-in endpoints. The user can see, edit, pin, export and delete everything."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from app.api.deps import CurrentUserDep, SessionFactoryDep, enforce_user_limit
from app.core.errors import ProblemError
from app.repositories.memory import MemoryRepository
from app.schemas.memory import (
    CheckInOut,
    CheckInPatch,
    MemoryKind,
    MemoryOut,
    MemoryPage,
    MemoryPatch,
    WipeRequest,
)
from app.services.embeddings import Embedder
from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/memories", tags=["memories"])
checkins_router = APIRouter(prefix="/checkins", tags=["checkins"])


@router.get("", response_model=MemoryPage)
async def list_memories(
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
    kind: MemoryKind | None = None,
    pinned: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MemoryPage:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        rows = await repo.list_memories(kind=kind, pinned=pinned, limit=limit, offset=offset)
        return MemoryPage(items=[MemoryOut.model_validate(r) for r in rows])


@router.get("/export")
async def export_memories(user: CurrentUserDep, session_factory: SessionFactoryDep) -> JSONResponse:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        rows = await repo.list_memories(kind=None, pinned=None, limit=10_000, offset=0)
        body = {
            "exported_at": datetime.now(UTC).isoformat(),
            "memories": [MemoryOut.model_validate(r).model_dump(mode="json") for r in rows],
        }
    return JSONResponse(
        content=body,
        headers={"Content-Disposition": 'attachment; filename="optimus-memories.json"'},
    )


@router.patch("/{memory_id}", response_model=MemoryOut)
async def update_memory(
    request: Request,
    memory_id: uuid.UUID,
    body: MemoryPatch,
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
) -> MemoryOut:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        memory = await repo.get(memory_id)
        if memory is None:
            raise ProblemError(404, "memory-not-found", "Memory not found")
        if body.pinned is not None:
            memory.pinned = body.pinned
        if body.content is not None:
            embedder: Embedder = request.app.state.embedder
            memory.content = body.content.strip()
            memory.embedding = (await embedder.embed([memory.content]))[0]
        await session.flush()
        out = MemoryOut.model_validate(memory)
        await session.commit()
    return out


@router.delete("/{memory_id}", status_code=204)
async def delete_memory(
    memory_id: uuid.UUID, user: CurrentUserDep, session_factory: SessionFactoryDep
) -> None:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        memory = await repo.get(memory_id)
        if memory is None:
            raise ProblemError(404, "memory-not-found", "Memory not found")
        await repo.soft_delete(memory, datetime.now(UTC))
        await session.commit()


@router.delete("", dependencies=[Depends(enforce_user_limit)])
async def wipe_memories(
    body: Annotated[WipeRequest, Body()],
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
) -> dict[str, int]:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        count = await repo.wipe(datetime.now(UTC))
        await session.commit()
    return {"deleted": count}


@checkins_router.get("", response_model=list[CheckInOut])
async def list_due_checkins(
    user: CurrentUserDep, session_factory: SessionFactoryDep
) -> list[CheckInOut]:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        rows = await repo.due_checkins(datetime.now(UTC), limit=20)
        return [CheckInOut.model_validate(r) for r in rows]


@checkins_router.patch("/{checkin_id}", response_model=CheckInOut)
async def update_checkin(
    checkin_id: uuid.UUID,
    body: CheckInPatch,
    user: CurrentUserDep,
    session_factory: SessionFactoryDep,
) -> CheckInOut:
    async with session_factory() as session:
        repo = MemoryRepository(session, user.id)
        checkin = await repo.set_checkin_status(checkin_id, body.status)
        if checkin is None:
            raise ProblemError(404, "checkin-not-found", "Check-in not found")
        out = CheckInOut.model_validate(checkin)
        await session.commit()
    return out
